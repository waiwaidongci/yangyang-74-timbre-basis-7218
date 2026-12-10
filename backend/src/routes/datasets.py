from fastapi import APIRouter, Depends, Response

from src.constants.enums import Role
from src.models.base import Session
from src.schemas.requests import DatasetInput
from src.services import datasets
from src.services.auth import roles

router = APIRouter(prefix='/api/datasets', tags=['数据版本'])
inspect = roles(Role.ANALYST, Role.SUPERVISOR)


@router.get('')
def list_datasets(_user=Depends(inspect)):
    with Session() as db:
        return [datasets.describe(item) for item in datasets.list_recent(db)]


@router.post('', status_code=201)
def create_dataset(body: DatasetInput, response: Response, user=Depends(roles(Role.ANALYST))):
    with Session.begin() as db:
        item, inserted = datasets.save(db, body, user['sub'])
        if not inserted:
            response.status_code = 200
        return datasets.describe(item)


@router.get('/{dataset_id}')
def detail(dataset_id: int, _user=Depends(inspect)):
    with Session() as db:
        return datasets.describe(datasets.get(db, dataset_id), omit_rows=False)
