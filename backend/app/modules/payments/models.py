"""SQLAlchemy tables for payments.

Phase: 4 (cash on delivery), 10 (online payments)

Cash on delivery: one row, pending -> collected or failed.
Online: one row per attempt, pending -> paid, failed, cancelled, expired or review; a paid or
reviewed row whose whole amount went back becomes refunded.
payment_problems: what a person has to look at (money to send back, books that disagree).
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin

METHODS = ("cod", "bkash", "nagad")
STATUSES = (
    "pending",
    "collected",
    "paid",
    "failed",
    "cancelled",
    "expired",
    "review",
    "refunded",
)
PROBLEM_KINDS = (
    "amount_mismatch",
    "paid_after_cancel",
    "paid_twice",
    "refund_due",
    "missing_here",
    "missing_there",
    "refund_mismatch",
    "unknown_payment",
)


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Payment(IdTimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(_one_of("method", METHODS), name="method"),
        CheckConstraint(_one_of("status", STATUSES), name="status"),
        CheckConstraint("amount_poisha >= 0", name="amount_not_negative"),
        CheckConstraint("refunded_poisha >= 0", name="refunded_not_negative"),
        UniqueConstraint("provider_payment_id", name="uq_payments_provider_payment_id"),
        Index("ix_payments_status_created", "status", "created_at", "id"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    amount_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="pending")
    # The provider's transaction id, printed on the invoice.
    provider_ref: Mapped[str | None] = mapped_column(String(128))
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # online payments only
    provider: Mapped[str | None] = mapped_column(String(10))
    provider_payment_id: Mapped[str | None] = mapped_column(String(128))
    redirect_url: Mapped[str | None] = mapped_column(String(1000))
    # what the provider says was paid (it must equal amount_poisha to be accepted)
    paid_poisha: Mapped[int | None] = mapped_column(BigInteger)
    refunded_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PaymentProblem(IdTimestampMixin, Base):
    __tablename__ = "payment_problems"
    __table_args__ = (
        CheckConstraint(_one_of("kind", PROBLEM_KINDS), name="kind"),
        CheckConstraint("status IN ('open', 'reviewed')", name="status"),
        # the same cause is written once, however often it is seen
        UniqueConstraint("kind", "ref", name="uq_payment_problems_kind_ref"),
        Index("ix_payment_problems_status_created", "status", "created_at", "id"),
    )

    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    ref: Mapped[str] = mapped_column(String(160), nullable=False)
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True
    )
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payments.id", ondelete="RESTRICT"), index=True
    )
    method: Mapped[str | None] = mapped_column(String(8))
    provider_payment_id: Mapped[str | None] = mapped_column(String(128))
    expected_poisha: Mapped[int | None] = mapped_column(BigInteger)
    actual_poisha: Mapped[int | None] = mapped_column(BigInteger)
    # money that should go back to the customer (None: nothing to send)
    refund_poisha: Mapped[int | None] = mapped_column(BigInteger)
    detail: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, server_default="open")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(String(300))
    refund_reference: Mapped[str | None] = mapped_column(String(128))
