from fastapi import APIRouter, Depends, Response

from src.constants.enums import Role, RunStatus
from src.controllers.views import release_view
from src.models.base import Session
from src.schemas.requests import ReleaseInput
from src.services import releases, runs
from src.services.auth import current_user, roles
from src.services.errors import BusinessError
from src.utils.content import csv_rows

router = APIRouter(prefix='/api/runs', tags=['交接与导出'])


def download(items, filename):
    return Response(csv_rows(items), media_type='text/csv', headers={
        'Content-Disposition': f'attachment; filename="{filename}"',
    })


@router.get('/{run_id}/results.csv')
def export(run_id: int, user=Depends(current_user)):
    with Session() as db:
        run, _review = runs.get_visible(db, run_id, user['role'])
        if run.status != RunStatus.SUCCEEDED:
            raise BusinessError('计算尚无可下载结果', 409)
        return download(run.result['items'], f'run-{run_id}.csv')


@router.put('/{run_id}/release')
def publish(run_id: int, body: ReleaseInput, user=Depends(roles(Role.SUPERVISOR))):
    with Session.begin() as db:
        return release_view(releases.publish(db, run_id, body, user['sub']))


@router.get('/{run_id}/release')
def manifest(run_id: int, user=Depends(current_user)):
    with Session() as db:
        runs.get_visible(db, run_id, user['role'])
        return release_view(releases.lookup(db, run_id))


@router.get('/{run_id}/release.csv')
def handoff(run_id: int, user=Depends(current_user)):
    with Session() as db:
        run, _review = runs.get_visible(db, run_id, user['role'])
        release = releases.lookup(db, run_id)
        items = [item for item in run.result['items'] if not release.actions or item['action'] in release.actions]
        return download(items, f'release-{release.id}.csv')
