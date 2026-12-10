import logging
import sys
import time

from sqlalchemy import text

from src.models.base import Session
from src.services.broker import redis
from src.services.runs import execute_next

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
HEARTBEAT = 'desk:worker-alive'


def main():
    while True:
        try:
            redis.set(HEARTBEAT, 'yes', ex=45)
            with Session.begin() as db:
                ran = execute_next(db)
            if not ran:
                redis.blpop('desk:wake', timeout=1)
        except Exception:
            logger.exception('Worker could not finish its cycle')
            time.sleep(2)


def health():
    with Session() as db:
        db.execute(text('SELECT 1'))
    return 0 if redis.get(HEARTBEAT) == 'yes' else 1


if __name__ == '__main__':
    if sys.argv[1:] == ['health']:
        sys.exit(health())
    main()
