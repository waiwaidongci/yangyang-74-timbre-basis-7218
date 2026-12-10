from fastapi import APIRouter, Depends

from src.constants.enums import Role
from src.controllers.views import audit_view, snapshot
from src.models.base import Session
from src.schemas.requests import ReviewInput
from src.services import audit, handovers, reviews, runs
from src.services.auth import roles

router = APIRouter(prefix='/api', tags=['复核及审计'])
supervisor = roles(Role.SUPERVISOR)


@router.put('/runs/{run_id}/review')
def review(run_id: int, body: ReviewInput, user=Depends(supervisor)):
    with Session() as probe:
        session_name = handovers.session_name_for_run(probe, run_id)
    with handovers.session_transaction(session_name) as db:
        # 与旧单首张交接单领取共用棚次锁：签字提交即生效边界。
        handovers.acquire_session_lock(db, session_name)
        reviews.submit(db, run_id, body, user['sub'])
        return snapshot(*runs.get_visible(db, run_id, user['role']))


@router.get('/audit')
def audit_log(_user=Depends(supervisor)):
    with Session() as db:
        return [audit_view(item) for item in audit.recent(db, 100)]
