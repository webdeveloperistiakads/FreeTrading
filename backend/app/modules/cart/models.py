"""SQLAlchemy tables for cart.

Phase: 4
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin
from app.core.limits import MAX_ITEM_QTY

MAX_QTY = MAX_ITEM_QTY


class Cart(IdTimestampMixin, Base):
    """One per person. updated_at is touched on every change; the expiry job reads it."""

    __tablename__ = "carts"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True, index=True
    )


class CartItem(IdTimestampMixin, Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        CheckConstraint("price_at_add_poisha >= 0", name="price_not_negative"),
        CheckConstraint(f"qty >= 1 AND qty <= {MAX_QTY}", name="qty_range"),
        UniqueConstraint("cart_id", "variant_id", name="uq_cart_items_cart_variant"),
    )

    # clock_timestamp, not now(): lines added in one transaction still keep their order.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False
    )
    cart_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("carts.id", ondelete="CASCADE"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_variants.id"), nullable=False, index=True
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    price_at_add_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
