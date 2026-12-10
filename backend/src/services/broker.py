import logging

from redis import Redis
from redis.exceptions import RedisError

from src.config.runtime import REDIS
from src.services.memory_redis import MemoryRedis

logger = logging.getLogger(__name__)

if REDIS.startswith('memory://'):
    redis = MemoryRedis()
else:
    redis = Redis.from_url(REDIS, socket_connect_timeout=2, socket_timeout=3, decode_responses=True)


def wake_worker():
    try:
        with redis.pipeline() as channel:
            channel.lpush('desk:wake', 'new')
            channel.ltrim('desk:wake', 0, 31)
            channel.execute()
    except RedisError:
        # The relational database is authoritative. The worker also polls it.
        pass
    except Exception:  # 内存替身或异常环境下不应阻断发单
        logger.debug('wake worker failed', exc_info=True)
