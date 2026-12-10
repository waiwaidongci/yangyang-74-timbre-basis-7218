from fastapi import APIRouter, Depends

from src.constants.enums import Role
from src.controllers.views import snapshot
from src.models.base import Session
from src.schemas.requests import RunInput
from src.services import runs
from src.services.auth import current_user, roles
from src.services.broker import wake_worker

router = APIRouter(prefix='/api/runs', tags=['计算'])


@router.get('')
def list_runs(user=Depends(current_user)):
    with Session() as db:
        return [snapshot(run, review) for run, review in runs.recent(db, user['role'])]


@router.post('', status_code=202)
def start(body: RunInput, user=Depends(roles(Role.ANALYST))):
    with Session.begin() as db:
        response = snapshot(runs.queue(db, body, user['sub']), None)
    wake_worker()
    return response


@router.get('/{run_id}')
def detail(run_id: int, user=Depends(current_user)):
    with Session() as db:
        return snapshot(*runs.get_visible(db, run_id, user['role']))
