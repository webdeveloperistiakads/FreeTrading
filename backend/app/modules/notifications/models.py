"""SQLAlchemy tables for notifications: the delivery log.

Phase: 1
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    PrimaryKeyConstraint,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin
from app.core.partitions import BY_RANGE, MonthlyPartitioned, prepare_new_table

CHANNELS = ("sms", "email", "in_app")
STATUSES = ("queued", "sent", "failed")


class Notification(IdTimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("channel IN ('sms', 'email', 'in_app')", name="channel_valid"),
        CheckConstraint("status IN ('queued', 'sent', 'failed')", name="status_valid"),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    # The shop an in-app message is for.
    seller_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), index=True
    )
    channel: Mapped[str] = mapped_column(String(8), nullable=False)
    to_address: Mapped[str] = mapped_column(String(255), nullable=False)
    template: Mapped[str] = mapped_column(String(80), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(
        String(8), nullable=False, server_default="queued", index=True
    )
    provider_ref: Mapped[str | None] = mapped_column(String(128))
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SmsMessage(MonthlyPartitioned, IdTimestampMixin, Base):
    """One text we tried to send. The message itself is never stored: it can hold a login code.
    The id is the id of the Celery task that sends it, and one id has one row (a trigger)."""

    __tablename__ = "sms_messages"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'sent', 'failed')", name="status_valid"),
        Index("ix_sms_messages_created", "created_at", "id"),
        Index("ix_sms_messages_status_created", "status", "created_at", "id"),
        PrimaryKeyConstraint("id", "created_at"),
        BY_RANGE,
    )

    to_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    template: Mapped[str] = mapped_column(String(80), nullable=False)
    parts: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, server_default="queued")
    provider_message_id: Mapped[str | None] = mapped_column(String(128))
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


prepare_new_table(SmsMessage.__table__)  # type: ignore[arg-type]


class DeferredTask(IdTimestampMixin, Base):
    """A background task that could not be queued (the queue was unreachable). The beat job
    "tasks.redeliver" queues it later, with this id as the task id, and removes the row."""

    __tablename__ = "deferred_tasks"
    __table_args__ = (Index("ix_deferred_tasks_created", "created_at", "id"),)

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    args: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
