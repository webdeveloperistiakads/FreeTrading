"""SQLAlchemy tables for invoices.

Phase: 4

Invoice numbers come from a PostgreSQL sequence, so two orders can never get the same one.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Sequence, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin

invoice_number_seq = Sequence("invoice_number_seq", metadata=Base.metadata)


class Invoice(IdTimestampMixin, Base):
    __tablename__ = "invoices"

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    number: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    pdf_key: Mapped[str | None] = mapped_column(String(255))
    totals: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
