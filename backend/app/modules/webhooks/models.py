"""SQLAlchemy tables for webhooks: the inbox.

Phase: 1
"""

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin


class WebhookInbox(IdTimestampMixin, Base):
    """Every webhook is stored first, then processed by a Celery task."""

    __tablename__ = "webhooks_inbox"
    __table_args__ = (
        UniqueConstraint("provider", "event_id", name="uq_webhooks_inbox_provider_event"),
        CheckConstraint("status IN ('received', 'processed', 'failed')", name="status_valid"),
    )

    provider: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    headers: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    signature_ok: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="received", index=True
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    error: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
