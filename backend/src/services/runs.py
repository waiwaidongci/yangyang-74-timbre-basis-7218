import logging

from sqlalchemy import select

from src.constants.enums import Decision, Role, RunStatus
from src.domain.analysis import compute
from src.domain.spec import ACTIONS, REQUIRED_GROUPS
from src.models.base import utc_now
from src.models.datasets import Dataset
from src.models.reviews import Review
from src.models.runs import Run
from src.services.audit import record
from src.services.datasets import get
from src.services.errors import BusinessError
from src.services.validation import checked_settings
from src.utils.content import canonical_json

logger = logging.getLogger(__name__)


def queue(db, body, actor):
    dataset = get(db, body.dataset_id)
    settings = checked_settings(body.settings)
    run = Run(dataset_id=dataset.id, settings=settings, owner=actor)
    db.add(run)
    db.flush()
    record(db, actor, 'run.queued', run.id)
    return run


def get_visible(db, run_id, role):
    query = select(Run, Review).outerjoin(Review, Review.run_id == Run.id).where(Run.id == run_id)
    if role == Role.VIEWER:
        query = query.where(Review.decision == Decision.APPROVED)
    row = db.execute(query).first()
    if row is None:
        raise BusinessError('没有可查看的计算单', 404)
    return row


def recent(db, role):
    query = select(Run, Review).outerjoin(Review, Review.run_id == Run.id)
    if role == Role.VIEWER:
        query = query.where(Review.decision == Decision.APPROVED)
    return db.execute(query.order_by(Run.id.desc()).limit(100)).all()


def execute_next(db):
    query = select(Run).where(Run.status == RunStatus.QUEUED).order_by(Run.id).limit(1)
    run = db.scalar(query.with_for_update(skip_locked=True))
    if run is None:
        return False
    try:
        rows = db.get(Dataset, run.dataset_id).rows
        if missing := set(REQUIRED_GROUPS) - {row['group'] for row in rows}:
            raise ValueError(f'缺少数据分组 {", ".join(sorted(missing))}')
        result = compute(rows, run.settings)
        items = result['items']
        keys = [item['key'] for item in items]
        if not items or len(set(keys)) != len(keys) or any(item['action'] not in ACTIONS for item in items):
            raise ValueError('计算结果为空、重复或包含未知动作')
        canonical_json(result)
        run.result, run.status = result, RunStatus.SUCCEEDED
    except ValueError as error:
        run.status, run.error = RunStatus.FAILED, (str(error) or '样本无法计算')[:450]
    except Exception:
        logger.exception('Run %s failed', run.id)
        run.status, run.error = RunStatus.FAILED, '计算过程中发生异常'
    run.finished_at = utc_now()
    record(db, 'worker', f'run.{run.status}', run.id)
    return True
