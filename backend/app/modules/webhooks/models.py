"""SQLAlchemy tables for webhooks: the inbox.

Phase: 1
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin
from app.core.partitions import BY_RANGE, MonthlyPartitioned, prepare_new_table


class WebhookInbox(MonthlyPartitioned, IdTimestampMixin, Base):
    """Every webhook is stored first, then processed by a Celery task. One event of a provider is
    stored once: a trigger claims it in webhook_event_keys."""

    __tablename__ = "webhooks_inbox"
    __table_args__ = (
        Index("ix_webhooks_inbox_provider_event", "provider", "event_id"),
        CheckConstraint("status IN ('received', 'processed', 'failed')", name="status_valid"),
        PrimaryKeyConstraint("id", "created_at"),
        BY_RANGE,
    )

    provider: Mapped[str] = mapped_column(String(32), nullable=False)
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


class WebhookEventKey(IdTimestampMixin, Base):
    """The events that were ever received. Not split by month and never archived, so that a message
    sent again months later is still known."""

    __tablename__ = "webhook_event_keys"
    __table_args__ = (
        UniqueConstraint("provider", "event_id", name="uq_webhook_event_keys_provider_event"),
    )

    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    event_id: Mapped[str] = mapped_column(String(128), nullable=False)


prepare_new_table(WebhookInbox.__table__)  # type: ignore[arg-type]
