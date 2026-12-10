from datetime import datetime, timezone

from sqlalchemy import DateTime, create_engine
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from src.config.runtime import DSN


UTC_DATETIME = DateTime().with_variant(DATETIME(fsp=6), "mysql")


class Base(DeclarativeBase):
    pass


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


engine = create_engine(DSN, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)
