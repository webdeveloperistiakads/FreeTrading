"""SQLAlchemy tables for payments.

Phase: 4 (cash on delivery)
"""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin


class Payment(IdTimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("method IN ('cod', 'bkash', 'nagad')", name="method"),
        CheckConstraint("status IN ('pending', 'collected', 'failed', 'refunded')", name="status"),
        CheckConstraint("amount_poisha >= 0", name="amount_not_negative"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    amount_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="pending", index=True
    )
    provider_ref: Mapped[str | None] = mapped_column(String(128))
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
