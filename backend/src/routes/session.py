import threading
import time

from fastapi import APIRouter, Depends, Request
from redis.exceptions import RedisError

from src.schemas.requests import Credentials
from src.services.auth import current_user, sign_in
from src.services.broker import redis
from src.services.errors import BusinessError

router = APIRouter(prefix='/api/auth')

# Redis 不可用时的进程内登录限流兜底（验收/本地无 Redis 环境）。
_fallback_lock = threading.Lock()
_fallback_hits: dict[str, tuple[int, float]] = {}


def _fallback_rate_limited(address: str, limit: int = 60, window: float = 30.0) -> bool:
    now = time.monotonic()
    with _fallback_lock:
        count, reset_at = _fallback_hits.get(address, (0, now + window))
        if now >= reset_at:
            count, reset_at = 0, now + window
        count += 1
        _fallback_hits[address] = (count, reset_at)
        return count > limit


@router.post('/login')
def login(body: Credentials, request: Request):
    address = request.client.host if request.client else 'local'
    try:
        with redis.pipeline() as transaction:
            key = f'desk:login:{address}'
            count, _ = transaction.incr(key).expire(key, 30, nx=True).execute()
        if count > 60:
            raise BusinessError('登录尝试过多，请稍后重试', 429)
    except RedisError:
        if _fallback_rate_limited(address):
            raise BusinessError('登录尝试过多，请稍后重试', 429)
    return sign_in(body.email, body.password)


@router.get('/me')
def me(user=Depends(current_user)):
    return {'email': user['sub'], 'role': user['role']}
