from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, UTC_DATETIME, utc_now


class SessionLock(Base):
    """每个棚次一行的临界区锁：签字与首张交接单领取按棚次串行化。"""

    __tablename__ = "session_locks"
    name: Mapped[str] = mapped_column(String(100), primary_key=True)
    updated_at: Mapped[datetime] = mapped_column(UTC_DATETIME, default=utc_now)


class HandoverOrder(Base):
    """录音棚领到的交接单（领单即固化的不可变清单快照）。

    一个计算单最多开出一张第一张交接单（run_id 唯一）；重复领取/重试
    返回同一行与同一份 snapshot，不随棚次新版本签字而改换内容。
    """

    __tablename__ = "handover_orders"
    __table_args__ = (
        UniqueConstraint("run_id", name="uq_handover_order_run"),
        UniqueConstraint("claim_key", name="uq_handover_order_claim_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_no: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    session_name: Mapped[str] = mapped_column(String(100), index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), index=True)
    dataset_name: Mapped[str] = mapped_column(String(100))
    dataset_digest: Mapped[str] = mapped_column(String(64))
    claim_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    claimant: Mapped[str] = mapped_column(String(60))
    recipient: Mapped[str] = mapped_column(String(100))
    actions: Mapped[list] = mapped_column(JSON, default=list)
    snapshot: Mapped[dict] = mapped_column(JSON)
    disputed_keys: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="claimed", index=True)
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, default=utc_now)
    claimed_at: Mapped[datetime] = mapped_column(UTC_DATETIME, default=utc_now)
