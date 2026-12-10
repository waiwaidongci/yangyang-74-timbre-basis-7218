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
    redis_state = 'ok'
    try:
        redis.ping()
    except Exception:
        # 关系库是业务权威；Redis 仅用于排队唤醒与限流，缺失时不应拖垮健康检查。
        redis_state = 'unavailable'
    return {'status': 'ok', 'project': PROJECT, 'redis': redis_state}


@router.get('/project')
def describe(_user=Depends(current_user)):
    return {'slug': PROJECT, 'title': TITLE, 'summary': SUMMARY, 'algorithm': ALG,
            'fields': FIELDS, 'groups': REQUIRED_GROUPS, 'actions': ACTIONS,
            'settings': {key: {'default': value[0], 'min': value[1], 'max': value[2]}
                         for key, value in SETTINGS.items()}}
