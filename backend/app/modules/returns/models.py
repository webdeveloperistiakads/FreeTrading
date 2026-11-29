"""SQLAlchemy tables for returns: refunds.

Phase: 6 (refunds made by an admin); return requests by customers arrive in Phase 7
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Sequence,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin
from app.core.limits import MAX_ITEM_QTY

REFUND_METHODS = ("cash", "bkash", "nagad", "bank")
REFUND_STATUSES = ("pending", "processed", "cancelled")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Refund(IdTimestampMixin, Base):
    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint(f"qty <= {MAX_ITEM_QTY}", name="qty_max"),
        CheckConstraint(_one_of("method", REFUND_METHODS), name="method"),
        CheckConstraint(_one_of("status", REFUND_STATUSES), name="status"),
        CheckConstraint("amount_poisha > 0", name="amount_positive"),
        CheckConstraint("qty > 0", name="qty_positive"),
        Index("ix_refunds_created", "created_at", "id"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), nullable=False, index=True
    )
    seller_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("seller_orders.id"), nullable=False, index=True
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("order_items.id"), nullable=False, index=True
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    amount_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="pending", index=True
    )
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    # The bKash, Nagad or bank reference of the payment made by hand.
    reference: Mapped[str | None] = mapped_column(String(120))
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    processed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when a customer's return made this refund.
    return_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("return_requests.id"), index=True
    )


RETURN_STATUSES = (
    "requested",
    "approved",
    "rejected",
    "pickup_booked",
    "received",
    "refunded",
    "closed",
)
RETURN_REASONS = ("damaged", "wrong_item", "not_as_described", "size_issue", "changed_mind")
RESOLUTIONS = ("refund", "replacement")

return_number_seq = Sequence("return_number_seq", start=1, metadata=Base.metadata)


class ReturnRequest(IdTimestampMixin, Base):
    __tablename__ = "return_requests"
    __table_args__ = (
        CheckConstraint(_one_of("status", RETURN_STATUSES), name="status"),
        CheckConstraint(_one_of("reason", RETURN_REASONS), name="reason"),
        CheckConstraint(_one_of("resolution", RESOLUTIONS), name="resolution"),
        CheckConstraint(_one_of("refund_method", REFUND_METHODS), name="refund_method"),
        Index("ix_return_requests_seller_status", "seller_id", "status", "created_at"),
        Index("ix_return_requests_user_created", "user_id", "created_at", "id"),
    )

    number: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), nullable=False, index=True
    )
    seller_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("seller_orders.id"), nullable=False, index=True
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="requested", index=True
    )
    reason: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False, server_default="")
    # In the private bucket.
    photo_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    resolution: Mapped[str] = mapped_column(String(12), nullable=False)
    refund_method: Mapped[str] = mapped_column(String(8), nullable=False)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_reason: Mapped[str | None] = mapped_column(String(300))
    # The courier that fetches the goods back ("manual": the shop collects them).
    pickup_courier: Mapped[str | None] = mapped_column(String(10))
    pickup_tracking_code: Mapped[str | None] = mapped_column(String(80))
    pickup_error: Mapped[str | None] = mapped_column(String(300))
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False, index=True
    )


class ReturnItem(IdTimestampMixin, Base):
    __tablename__ = "return_items"
    __table_args__ = (
        CheckConstraint(f"qty <= {MAX_ITEM_QTY}", name="qty_max"),
        CheckConstraint("qty > 0", name="qty_positive"),
    )

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("order_items.id"), nullable=False, index=True
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
