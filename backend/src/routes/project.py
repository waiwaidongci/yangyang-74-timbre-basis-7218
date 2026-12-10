from fastapi import APIRouter, Depends
from sqlalchemy import text

from src.config.runtime import PROJECT
from src.domain.spec import ACTIONS, ALG, FIELDS, REQUIRED_GROUPS, SETTINGS, SUMMARY, TITLE
from src.models.base import Session
from src.services.auth import current_user
from src.services.broker import redis

router = APIRouter(prefix='/api', tags=['服务与算法'])


@router.get('/health')
def health():
    with Session() as db:
        db.execute(text('SELECT 1'))
    redis.ping()
    return {'status': 'ok', 'project': PROJECT}


@router.get('/project')
def describe(_user=Depends(current_user)):
    return {'slug': PROJECT, 'title': TITLE, 'summary': SUMMARY, 'algorithm': ALG,
            'fields': FIELDS, 'groups': REQUIRED_GROUPS, 'actions': ACTIONS,
            'settings': {key: {'default': value[0], 'min': value[1], 'max': value[2]}
                         for key, value in SETTINGS.items()}}
