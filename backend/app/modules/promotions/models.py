"""SQLAlchemy tables for promotions: flash sales and coupons.

Phase: 3
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    true,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin


class FlashSale(IdTimestampMixin, Base):
    __tablename__ = "flash_sales"

    title: Mapped[str] = mapped_column(String(120), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())


class FlashSaleItem(IdTimestampMixin, Base):
    __tablename__ = "flash_sale_items"
    __table_args__ = (
        CheckConstraint("sale_price_poisha >= 0", name="sale_price_not_negative"),
        CheckConstraint("sold >= 0 AND sold <= stock_limit", name="sold_within_limit"),
        CheckConstraint("per_user_limit >= 1", name="per_user_limit_positive"),
        UniqueConstraint("flash_sale_id", "variant_id", name="uq_flash_sale_items_sale_variant"),
    )

    flash_sale_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("flash_sales.id", ondelete="CASCADE"),
        nullable=False,
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_variants.id"), nullable=False, index=True
    )
    sale_price_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    stock_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    per_user_limit: Mapped[int] = mapped_column(Integer, nullable=False, server_default="3")
    sold: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class Coupon(IdTimestampMixin, Base):
    __tablename__ = "coupons"
    __table_args__ = (
        CheckConstraint(
            "value > 0 AND min_order_poisha >= 0 AND max_discount_poisha > 0",
            name="amounts_not_negative",
        ),
        CheckConstraint("type IN ('percent', 'fixed')", name="type"),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)  # always UPPERCASE
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    # percent: value is 1 to 100. fixed: value is poisha.
    value: Mapped[int] = mapped_column(BigInteger, nullable=False)
    min_order_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    max_discount_poisha: Mapped[int | None] = mapped_column(BigInteger)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    usage_limit: Mapped[int | None] = mapped_column(Integer)
    per_user_limit: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    seller_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id"), index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())


class CouponRedemption(IdTimestampMixin, Base):
    __tablename__ = "coupon_redemptions"
    __table_args__ = (CheckConstraint("discount_poisha >= 0", name="discount_not_negative"),)

    coupon_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("coupons.id"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    order_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    discount_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
