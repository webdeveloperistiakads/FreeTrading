"""SQLAlchemy tables for catalog: categories, brands, products, variants, images, attributes, stock.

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
    Index,
    Integer,
    Numeric,
    String,
    Text,
    false,
    true,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin

PRODUCT_STATUSES = ("draft", "pending_review", "active", "rejected", "archived")
STOCK_REASONS = ("order_reserved", "order_cancelled", "order_returned", "manual", "restock")


class Category(IdTimestampMixin, Base):
    __tablename__ = "categories"

    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categories.id"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    # The duotone icon name the frontend draws (for example "headphones").
    icon_key: Mapped[str | None] = mapped_column(String(60))
    image_key: Mapped[str | None] = mapped_column(String(255))
    # Soft tile colour the site uses (peach, sky, mint, lavender, sand, pink).
    tint: Mapped[str] = mapped_column(String(20), nullable=False, server_default="sand")
    show_in_nav: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0", index=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=true(), index=True
    )


class Brand(IdTimestampMixin, Base):
    __tablename__ = "brands"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    logo_key: Mapped[str | None] = mapped_column(String(255))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Product(IdTimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint(
            "min_price_poisha >= 0 AND compare_at_price_poisha >= 0", name="prices_not_negative"
        ),
        CheckConstraint(
            "status IN ('draft', 'pending_review', 'active', 'rejected', 'archived')", name="status"
        ),
        Index("ix_products_public_list", "status", "deleted_at", "category_id"),
        # newest first, for the home page and lists by date
        Index("ix_products_status_created", "status", "created_at", "id"),
    )

    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id"), nullable=False, index=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categories.id"), nullable=False, index=True
    )
    brand_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brands.id"), index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=""
    )  # sanitised HTML
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="draft")
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    is_medicine: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false(), index=True
    )
    needs_prescription: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false()
    )
    return_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="7")
    cod: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    tint: Mapped[str] = mapped_column(String(20), nullable=False, server_default="sand")
    rating_avg: Mapped[float] = mapped_column(
        Numeric(3, 2), nullable=False, server_default="0", index=True
    )
    rating_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    sold_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0", index=True)
    # Kept in step with the variants (cheapest active variant) so lists can filter and sort by price.
    min_price_poisha: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="0", index=True
    )
    compare_at_price_poisha: Mapped[int | None] = mapped_column(BigInteger)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProductVariant(IdTimestampMixin, Base):
    __tablename__ = "product_variants"
    __table_args__ = (
        CheckConstraint("reserved <= stock", name="reserved_within_stock"),
        CheckConstraint("price_poisha >= 0", name="price_not_negative"),
        CheckConstraint("compare_at_price_poisha >= 0", name="compare_price_not_negative"),
        CheckConstraint("weight_grams >= 0", name="weight_not_negative"),
        CheckConstraint("stock >= 0", name="stock_not_negative"),
        CheckConstraint("reserved >= 0", name="reserved_not_negative"),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id"), nullable=False, index=True
    )
    sku: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    swatch: Mapped[str | None] = mapped_column(String(20))  # CSS colour of the swatch dot
    price_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    compare_at_price_poisha: Mapped[int | None] = mapped_column(BigInteger)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    reserved: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    weight_grams: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())


class ProductImage(IdTimestampMixin, Base):
    __tablename__ = "product_images"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id"), nullable=False, index=True
    )
    variant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_variants.id"), index=True
    )
    # The main file (for uploads: images/<id>-800.webp; the 320 and 1600 files sit next to it).
    key: Mapped[str] = mapped_column(String(255), nullable=False)
    alt: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)


class ProductAttribute(IdTimestampMixin, Base):
    __tablename__ = "product_attributes"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    value: Mapped[str] = mapped_column(String(500), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class StockMovement(IdTimestampMixin, Base):
    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint(
            "reason IN ('order_reserved', 'order_cancelled', 'order_returned', 'manual', 'restock')",
            name="reason",
        ),
    )

    variant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_variants.id"), nullable=False, index=True
    )
    change: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(20), nullable=False)
    reference_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
