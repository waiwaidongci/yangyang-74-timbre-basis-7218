"""棚次版本谱系与交接单领取：版本识别、争议挂起、签字边界与重试幂等。"""

import threading
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.constants.enums import Decision
from src.domain.handoff import (
    DISPATCH_WITHHELD,
    HOLD_REASON_DISPUTED,
    RECAPTURE_ACTIONS,
    build_snapshot,
    diff_versions,
    gate_decision,
)
from src.models.base import Session
from src.models.datasets import Dataset
from src.models.handovers import HandoverOrder, SessionLock
from src.models.releases import Release
from src.models.reviews import Review
from src.models.runs import Run
from src.services.audit import record
from src.services.errors import BusinessError
from src.controllers.views import release_view

# 同进程内按棚次串行化“签字生效”与“首张交接单领取”两个临界区。
_process_guard = threading.Lock()
_process_locks: dict[str, threading.RLock] = {}


def process_lock(session_name: str) -> threading.RLock:
    with _process_guard:
        lock = _process_locks.get(session_name)
        if lock is None:
            lock = threading.RLock()
            _process_locks[session_name] = lock
        return lock


@contextmanager
def session_transaction(session_name: str):
    """持有棚次级进程锁并管理一个提交事务，覆盖检查、写入与提交边界。"""
    lock = process_lock(session_name)
    lock.acquire()
    db = Session()
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()
        lock.release()


def acquire_session_lock(db, session_name: str):
    """数据库侧棚次锁（MySQL 行锁跨进程生效；SQLite 下由进程锁与写串行兜底）。"""
    lock_row = db.get(SessionLock, session_name)
    if lock_row is None:
        try:
            with db.begin_nested():
                db.add(SessionLock(name=session_name))
                db.flush()
        except IntegrityError:
            pass
    db.execute(select(SessionLock.name).where(SessionLock.name == session_name).with_for_update())


def get_run(db, run_id: int) -> Run:
    run = db.get(Run, run_id)
    if run is None:
        raise BusinessError('计算单不存在', 404)
    return run


def session_name_for_run(db, run_id: int) -> str:
    row = db.execute(
        select(Dataset.name)
        .join(Run, Run.dataset_id == Dataset.id)
        .where(Run.id == run_id)
    ).first()
    if row is None:
        raise BusinessError('计算单不存在', 404)
    return row[0]


def session_datasets(db, session_name: str) -> list[Dataset]:
    return list(db.scalars(
        select(Dataset).where(Dataset.name == session_name).order_by(Dataset.id)
    ).all())


def version_stamp(dataset: Dataset) -> dict:
    created = dataset.created_at
    return {
        'dataset_id': dataset.id,
        'name': dataset.name,
        'sha256': dataset.digest,
        'created_at': created.isoformat() if hasattr(created, 'isoformat') else created,
    }


def approved_review(db, run_id: int):
    return db.scalar(select(Review).where(
        Review.run_id == run_id, Review.decision == Decision.APPROVED
    ))


def signed_newer_review(db, session_name: str, base_dataset_id: int):
    """同一棚次中，比基础版本更新的数据版本上是否已有签字生效的复核。"""
    return db.execute(
        select(Review, Run, Dataset)
        .join(Run, Run.id == Review.run_id)
        .join(Dataset, Dataset.id == Run.dataset_id)
        .where(
            Dataset.name == session_name,
            Dataset.id > base_dataset_id,
            Review.decision == Decision.APPROVED,
        )
        .order_by(Review.created_at.desc(), Review.id.desc())
    ).first()


def signed_review_for_dataset(db, dataset_id: int):
    """指定数据版本（棚次的某个版本）上是否存在已签字的批准复核。"""
    return db.execute(
        select(Review, Run)
        .join(Run, Run.id == Review.run_id)
        .where(Run.dataset_id == dataset_id, Review.decision == Decision.APPROVED)
        .order_by(Review.created_at.desc(), Review.id.desc())
    ).first()


def latest_diff(db, dataset: Dataset):
    versions = session_datasets(db, dataset.name)
    latest = versions[-1]
    if latest.id == dataset.id:
        return latest, {'changed_keys': [], 'added_keys': [], 'removed_keys': []}
    return latest, diff_versions(dataset.rows, latest.rows)


def _validate_actions(actions):
    if set(actions) - set(('approve', 'record_noise', 'record_voicing', 'manual_review')):
        raise BusinessError('包含未声明的交接动作')
    if len(set(actions)) != len(actions):
        raise BusinessError('交接动作有重复')


def handover_view(order: HandoverOrder) -> dict:
    return {
        'id': order.id,
        'order_no': order.order_no,
        'status': order.status,
        'session_name': order.session_name,
        'run_id': order.run_id,
        'version': {
            'dataset_id': order.dataset_id,
            'name': order.dataset_name,
            'sha256': order.dataset_digest,
        },
        'claim_key': order.claim_key,
        'claimant': order.claimant,
        'recipient': order.recipient,
        'actions': order.actions,
        'disputed_keys': list(order.disputed_keys or []),
        'snapshot': order.snapshot,
        'created_at': order.created_at,
        'claimed_at': order.claimed_at,
    }


def claim_order(db, run_id: int, body, actor: str):
    """领取（或重试领取）某张旧计算单的第一张交接单。

    返回 ``(order, created)``；重试命中已有单子时 ``created=False`` 且
    原样返回固化快照。
    """
    run = get_run(db, run_id)
    dataset = db.get(Dataset, run.dataset_id)
    session_name = dataset.name
    acquire_session_lock(db, session_name)

    if approved_review(db, run_id) is None:
        raise BusinessError('请先通过复核再领取交接单', 409)

    existing = db.scalar(select(HandoverOrder).where(HandoverOrder.run_id == run_id))
    if existing is not None:
        return existing, False

    claim_key = getattr(body, 'claim_key', None)
    if claim_key:
        by_key = db.scalar(select(HandoverOrder).where(HandoverOrder.claim_key == claim_key))
        if by_key is not None:
            return by_key, False

    signed_row = signed_newer_review(db, session_name, dataset.id)
    allowed, reason = gate_decision(
        has_existing_order=False,
        has_signed_newer_version=bool(signed_row),
    )
    if not allowed:
        raise BusinessError(
            '同一棚次的新版数据已签字生效，旧计算单不能再开出第一张交接单',
            409, code=reason,
        )

    _validate_actions(list(body.actions or []))
    latest, diff = latest_diff(db, dataset)
    disputed_keys = diff['changed_keys']
    new_signed = signed_newer_review(db, session_name, dataset.id) is not None
    snapshot = build_snapshot(
        run.result or {},
        actions=list(body.actions or []),
        disputed_keys=disputed_keys,
        base_version=version_stamp(dataset),
        latest_version=version_stamp(latest),
        new_version_signed=new_signed,
    )

    order = HandoverOrder(
        order_no='',
        session_name=session_name,
        run_id=run.id,
        dataset_id=dataset.id,
        dataset_name=dataset.name,
        dataset_digest=dataset.digest,
        claim_key=claim_key,
        claimant=actor,
        recipient=body.recipient,
        actions=list(body.actions or []),
        snapshot=snapshot,
        disputed_keys=disputed_keys,
        status='claimed',
    )
    db.add(order)
    db.flush()
    order.order_no = f'HO-{order.id:06d}'
    record(db, actor, 'handover.claimed', order.id)
    return order, True


def get_order(db, order_id: int) -> HandoverOrder:
    order = db.get(HandoverOrder, order_id)
    if order is None:
        raise BusinessError('交接单不存在', 404)
    return order


def list_orders(db, limit: int = 200) -> list[HandoverOrder]:
    return list(db.scalars(
        select(HandoverOrder).order_by(HandoverOrder.id.desc()).limit(limit)
    ).all())


def order_for_run(db, run_id: int):
    return db.scalar(select(HandoverOrder).where(HandoverOrder.run_id == run_id))


def session_detail(db, session_name: str) -> dict:
    datasets = session_datasets(db, session_name)
    if not datasets:
        raise BusinessError('棚次不存在', 404)
    versions = []
    for dataset in datasets:
        runs = list(db.scalars(
            select(Run).where(Run.dataset_id == dataset.id).order_by(Run.id)
        ).all())
        run_views = []
        for run in runs:
            review = db.scalar(select(Review).where(Review.run_id == run.id))
            order = order_for_run(db, run.id)
            release = db.scalar(select(Release).where(Release.run_id == run.id))
            run_views.append({
                'id': run.id,
                'status': run.status,
                'settings': run.settings,
                'created_at': run.created_at,
                'finished_at': run.finished_at,
                'error': run.error,
                'review': None if review is None else {
                    'decision': review.decision, 'note': review.note,
                    'by': review.by, 'created_at': review.created_at,
                },
                'release_id': release.id if release else None,
                'handover_order_id': order.id if order else None,
                'handover_order_no': order.order_no if order else None,
            })
        versions.append({
            **{
                'id': dataset.id,
                'name': dataset.name,
                'sha256': dataset.digest,
                'row_count': len(dataset.rows),
                'created_at': dataset.created_at,
            },
            'runs': run_views,
        })
    latest = datasets[-1]
    _, diff = latest_diff(db, datasets[0]) if len(datasets) > 1 else (latest, diff_versions([], latest.rows))
    latest_signed = signed_review_for_dataset(db, latest.id)
    return {
        'session_name': session_name,
        'version_count': len(datasets),
        'latest_dataset_id': latest.id,
        'signed': bool(latest_signed),
        'latest_signed': bool(latest_signed),
        'signed_review': None if latest_signed is None else {
            'run_id': latest_signed[1].id, 'decision': latest_signed[0].decision,
            'by': latest_signed[0].by, 'created_at': latest_signed[0].created_at,
        },
        'latest_diff': diff,
        'versions': versions,
    }


def list_sessions(db) -> list[dict]:
    names = list(db.scalars(select(Dataset.name).distinct().order_by(Dataset.name)).all())
    return [session_summary(db, name) for name in names]


def session_summary(db, session_name: str) -> dict:
    datasets = session_datasets(db, session_name)
    latest = datasets[-1]
    latest_signed = signed_review_for_dataset(db, latest.id)
    order_count = db.scalar(
        select(HandoverOrder.id).join(Run, Run.id == HandoverOrder.run_id)
        .join(Dataset, Dataset.id == Run.dataset_id)
        .where(Dataset.name == session_name)
        .limit(1)
    )
    return {
        'session_name': session_name,
        'version_count': len(datasets),
        'latest_dataset_id': latest.id,
        'latest_sha256': latest.digest,
        'latest_created_at': latest.created_at,
        'signed': bool(latest_signed),
        'latest_signed': bool(latest_signed),
        'has_handover': order_count is not None,
    }


def release_dispatch_view(db, release: Release) -> dict:
    """给既有 Release 交接视图补充棚次版本戳与争议派工状态（增量字段）。"""
    run = get_run(db, release.run_id)
    dataset = db.get(Dataset, run.dataset_id)
    latest, diff = latest_diff(db, dataset)
    disputed = set(diff['changed_keys'])
    signed_newer = signed_newer_review(db, dataset.name, dataset.id) is not None

    items = [
        item for item in (run.result or {}).get('items', [])
        if not release.actions or item.get('action') in release.actions
    ]
    dispatch = []
    ready = withheld = 0
    for item in items:
        if item.get('action') in RECAPTURE_ACTIONS:
            if item['key'] in disputed:
                state, reason = DISPATCH_WITHHELD, HOLD_REASON_DISPUTED
                dispatched = False
                withheld += 1
            else:
                state, reason, dispatched = 'dispatch', None, True
                ready += 1
        else:
            state, reason, dispatched = 'not_recapture', None, None
        dispatch.append({
            'key': item['key'],
            'action': item['action'],
            'recapture_rank': item.get('recapture_rank'),
            'dispatch_state': state,
            'dispatched': dispatched,
            'hold_reason': reason,
        })

    view = release_view(release)
    view.update({
        'session_name': dataset.name,
        'version': version_stamp(dataset),
        'latest_version': version_stamp(latest),
        'disputed_keys': diff['changed_keys'],
        'newer_version_signed': signed_newer,
        'dispatch': dispatch,
        'dispatch_count': ready,
        'withheld_count': withheld,
    })
    return view


def assert_legacy_release_allowed(db, run: Run):
    """旧 Release 开第一张交接时复用同一签字边界。"""
    dataset = db.get(Dataset, run.dataset_id)
    acquire_session_lock(db, dataset.name)
    if signed_newer_review(db, dataset.name, dataset.id) is not None:
        raise BusinessError(
            '同一棚次的新版数据已签字生效，旧计算单不能再开出第一张交接单',
            409, code='old_run_superseded_by_signed_session_version',
        )
