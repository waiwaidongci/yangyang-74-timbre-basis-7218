from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from src.constants.enums import RunStatus
from src.models.base import Base, UTC_DATETIME, utc_now


class Run(Base):
    __tablename__ = 'runs'
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey('datasets.id'), index=True)
    owner: Mapped[str] = mapped_column(String(60))
    settings: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default=RunStatus.QUEUED, index=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(String(450), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, default=utc_now)
    finished_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME, nullable=True)
