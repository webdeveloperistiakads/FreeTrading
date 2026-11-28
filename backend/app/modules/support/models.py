"""SQLAlchemy tables for support: tickets and their messages.

Phase: 7
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Sequence, String, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin

TICKET_STATUSES = ("open", "waiting_customer", "resolved", "closed")
AUTHOR_TYPES = ("customer", "staff")
REPLY_BY = ("call", "sms", "email")

# Ticket numbers start at FT-T-1001.
ticket_number_seq = Sequence("ticket_number_seq", start=1001, metadata=Base.metadata)


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class SupportTicket(IdTimestampMixin, Base):
    __tablename__ = "support_tickets"
    __table_args__ = (
        CheckConstraint(_one_of("status", TICKET_STATUSES), name="status"),
        CheckConstraint(_one_of("reply_by", REPLY_BY), name="reply_by"),
        Index("ix_support_tickets_status", "status", "updated_at", "id"),
        Index("ix_support_tickets_created", "created_at", "id"),
        Index("ix_support_tickets_user_created", "user_id", "created_at", "id"),
    )

    number: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str | None] = mapped_column(String(254))
    topic: Mapped[str] = mapped_column(String(60), nullable=False)
    order_number: Mapped[str | None] = mapped_column(String(28))
    message: Mapped[str] = mapped_column(String(3000), nullable=False)
    reply_by: Mapped[str] = mapped_column(String(5), nullable=False, server_default="sms")
    status: Mapped[str] = mapped_column(String(18), nullable=False, server_default="open")
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False
    )


class TicketMessage(IdTimestampMixin, Base):
    __tablename__ = "ticket_messages"
    __table_args__ = (CheckConstraint(_one_of("author_type", AUTHOR_TYPES), name="author_type"),)

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("support_tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_type: Mapped[str] = mapped_column(String(8), nullable=False)
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    body: Mapped[str] = mapped_column(String(3000), nullable=False)
    # In the private bucket.
    attachment_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False
    )
