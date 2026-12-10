from fastapi import APIRouter, Depends, Header, Response

from src.models.base import Session
from src.models.releases import Release
from src.schemas.requests import ClaimInput
from src.services import handovers
from src.services.auth import current_user
from src.utils.content import csv_rows

router = APIRouter(prefix='/api', tags=['棚次版本与交接单'])


@router.get('/sessions')
def list_sessions(_user=Depends(current_user)):
    with Session() as db:
        return handovers.list_sessions(db)


@router.get('/sessions/{session_name}')
def session_detail(session_name: str, _user=Depends(current_user)):
    with Session() as db:
        return handovers.session_detail(db, session_name)


def _claim(run_id: int, body: ClaimInput, idempotency_key: str | None, user: dict):
    if not body.claim_key and idempotency_key:
        body.claim_key = idempotency_key[:100]
    with Session() as probe:
        session_name = handovers.session_name_for_run(probe, run_id)
    with handovers.session_transaction(session_name) as db:
        order, created = handovers.claim_order(db, run_id, body, user['sub'])
        view = handovers.handover_view(order)
    view['replayed'] = not created
    return view, created


@router.post('/runs/{run_id}/handover-claims', status_code=201)
def claim_handover(run_id: int, body: ClaimInput, response: Response,
                   idempotency_key: str | None = Header(default=None, alias='Idempotency-Key'),
                   user=Depends(current_user)):
    view, created = _claim(run_id, body, idempotency_key, user)
    if not created:
        response.status_code = 200
    return view


@router.post('/runs/{run_id}/release/claim', status_code=201)
def claim_run_release(run_id: int, body: ClaimInput, response: Response,
                      idempotency_key: str | None = Header(default=None, alias='Idempotency-Key'),
                      user=Depends(current_user)):
    """``/api/runs/{run_id}/release`` 的领取动作别名。"""
    view, created = _claim(run_id, body, idempotency_key, user)
    if not created:
        response.status_code = 200
    return view


@router.post('/releases/{identifier}/claim', status_code=201)
def claim_by_release(identifier: int, body: ClaimInput, response: Response,
                     idempotency_key: str | None = Header(default=None, alias='Idempotency-Key'),
                     user=Depends(current_user)):
    """按交接记录（Release）ID 领取；若该 ID 不是 Release 则按计算单 ID 处理。"""
    with Session() as db:
        release = db.get(Release, identifier)
        run_id = release.run_id if release is not None else identifier
    view, created = _claim(run_id, body, idempotency_key, user)
    if not created:
        response.status_code = 200
    return view


@router.get('/runs/{run_id}/handover')
def run_handover(run_id: int, _user=Depends(current_user)):
    with Session() as db:
        order = handovers.order_for_run(db, run_id)
        if order is None:
            raise handovers.BusinessError('该计算单尚未被领取交接', 404)
        return handovers.handover_view(order)


@router.get('/handovers')
def list_handovers(_user=Depends(current_user)):
    with Session() as db:
        return [handovers.handover_view(order) for order in handovers.list_orders(db)]


@router.get('/handovers/{order_id}')
def handover_detail(order_id: int, _user=Depends(current_user)):
    with Session() as db:
        return handovers.handover_view(handovers.get_order(db, order_id))


@router.get('/handovers/{order_id}/csv')
def handover_csv(order_id: int, wave: str | None = None, _user=Depends(current_user)):
    with Session() as db:
        order = handovers.get_order(db, order_id)
        items = list(order.snapshot.get('items', []))
        if wave == 'first':
            items = [item for item in items if item.get('dispatch_state') == 'dispatch']
        return Response(
            csv_rows(items),
            media_type='text/csv',
            headers={'Content-Disposition': f'attachment; filename="handover-{order.id}.csv"'},
        )
