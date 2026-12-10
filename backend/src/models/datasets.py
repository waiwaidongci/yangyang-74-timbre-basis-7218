from datetime import datetime
import json

from sqlalchemy import String, Text
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.types import TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, UTC_DATETIME, utc_now
from src.utils.content import canonical_json


class ExactRows(TypeDecorator):
    """Store canonical JSON text verbatim so the snapshot is portable across databases."""

    impl = Text().with_variant(LONGTEXT(), 'mysql')
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return canonical_json(value)

    def process_result_value(self, value, dialect):
        return json.loads(value)


class Dataset(Base):
    __tablename__ = 'datasets'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    digest: Mapped[str] = mapped_column(String(64), unique=True)
    rows: Mapped[list] = mapped_column(ExactRows())
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, default=utc_now)
