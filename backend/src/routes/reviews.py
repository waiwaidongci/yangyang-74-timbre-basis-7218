from fastapi import APIRouter, Depends

from src.constants.enums import Role
from src.controllers.views import audit_view, snapshot
from src.models.base import Session
from src.schemas.requests import ReviewInput
from src.services import audit, reviews, runs
from src.services.auth import roles

router = APIRouter(prefix='/api', tags=['复核及审计'])
supervisor = roles(Role.SUPERVISOR)


@router.put('/runs/{run_id}/review')
def review(run_id: int, body: ReviewInput, user=Depends(supervisor)):
    with Session.begin() as db:
        reviews.submit(db, run_id, body, user['sub'])
        return snapshot(*runs.get_visible(db, run_id, user['role']))


@router.get('/audit')
def audit_log(_user=Depends(supervisor)):
    with Session() as db:
        return [audit_view(item) for item in audit.recent(db, 100)]
