"""SQLAlchemy tables for orders: orders, seller_orders, order_items, order_status_events.

Phase: 4

An order is what the customer placed. It is split into one seller order per shop; each seller order
moves through the state machine on its own. Names, prices, pictures and the address are copied
(snapshots) so later changes to a product or an address never change an old order.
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
    PrimaryKeyConstraint,
    String,
    Text,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin
from app.core.limits import MAX_ITEM_QTY
from app.core.partitions import BY_RANGE, MonthlyPartitioned, prepare_new_table
from app.modules.orders.state_machine import ACTOR_TYPES, ORDER_STATUSES, SELLER_ORDER_STATUSES

PAYMENT_STATUSES = ("unpaid", "paid", "refunded")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Order(IdTimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "subtotal_poisha >= 0 AND delivery_fee_poisha >= 0 AND discount_poisha >= 0",
            name="amounts_not_negative",
        ),
        CheckConstraint(_one_of("status", ORDER_STATUSES), name="status"),
        CheckConstraint("payment_method IN ('cod', 'bkash', 'nagad')", name="payment_method"),
        CheckConstraint(_one_of("payment_status", PAYMENT_STATUSES), name="payment_status"),
        CheckConstraint("total_poisha >= 0", name="total_not_negative"),
        Index("ix_orders_user_placed", "user_id", "placed_at", "id"),
        # the admin search by part of a number or of a phone
        Index(
            "ix_orders_number_trgm",
            "number",
            postgresql_using="gin",
            postgresql_ops={"number": "gin_trgm_ops"},
        ),
        Index(
            "ix_orders_ship_phone_trgm",
            "ship_phone",
            postgresql_using="gin",
            postgresql_ops={"ship_phone": "gin_trgm_ops"},
        ),
        Index(
            "ix_orders_unpaid_pay_by",
            "pay_by",
            postgresql_where=text("pay_by IS NOT NULL AND payment_status = 'unpaid'"),
        ),
    )

    number: Mapped[str] = mapped_column(String(24), nullable=False, unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="pending", index=True
    )
    subtotal_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    delivery_fee_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    discount_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    total_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    coupon_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("coupons.id"), index=True
    )
    payment_method: Mapped[str] = mapped_column(String(8), nullable=False, server_default="cod")
    payment_status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="unpaid", index=True
    )
    # online orders only: unpaid after this moment, the order is cancelled and the stock released
    pay_by: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # shipping address snapshot
    ship_name: Mapped[str] = mapped_column(String(120), nullable=False)
    ship_phone: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    ship_division: Mapped[str] = mapped_column(String(80), nullable=False)
    ship_district: Mapped[str] = mapped_column(String(80), nullable=False)
    ship_upazila: Mapped[str | None] = mapped_column(String(80))
    ship_area: Mapped[str] = mapped_column(String(80), nullable=False)
    ship_line: Mapped[str] = mapped_column(String(255), nullable=False)
    delivery_zone: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    placed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )


class SellerOrder(IdTimestampMixin, Base):
    __tablename__ = "seller_orders"
    __table_args__ = (
        CheckConstraint(
            "subtotal_poisha >= 0 AND delivery_fee_poisha >= 0 AND discount_poisha >= 0 AND commission_poisha >= 0 AND cash_collected_poisha >= 0",
            name="amounts_not_negative",
        ),
        CheckConstraint("commission_bps >= 0 AND commission_bps <= 10000", name="commission_rate"),
        CheckConstraint(_one_of("status", SELLER_ORDER_STATUSES), name="status"),
        Index("ix_seller_orders_seller_status", "seller_id", "status"),
        Index(
            "ix_seller_orders_number_trgm",
            "number",
            postgresql_using="gin",
            postgresql_ops={"number": "gin_trgm_ops"},
        ),
        Index("ix_seller_orders_cash_collected_at", "cash_collected_at"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id"), nullable=False
    )
    number: Mapped[str] = mapped_column(String(28), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="pending", index=True
    )
    subtotal_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # This parcel's share of the order's one delivery fee and of the coupon discount.
    delivery_fee_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    discount_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    commission_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    # The rate that commission was worked out with (basis points), fixed when the order was placed.
    commission_bps: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cancelled_reason: Mapped[str | None] = mapped_column(String(300))
    # Cash is collected parcel by parcel, when that parcel is delivered.
    cash_collected_poisha: Mapped[int | None] = mapped_column(BigInteger)
    cash_collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Filled when the parcel is booked (Phase 5, or an admin until then).
    courier_name: Mapped[str | None] = mapped_column(String(40))
    tracking_code: Mapped[str | None] = mapped_column(String(80))


class OrderItem(IdTimestampMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint(f"qty <= {MAX_ITEM_QTY}", name="qty_max"),
        CheckConstraint(
            "unit_price_poisha >= 0 AND list_price_poisha >= 0 AND line_total_poisha >= 0",
            name="amounts_not_negative",
        ),
        CheckConstraint("qty >= 1", name="qty_positive"),
    )

    seller_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("seller_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id"), nullable=False, index=True
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_variants.id"), nullable=False, index=True
    )
    flash_sale_item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("flash_sale_items.id"), index=True
    )
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    product_slug: Mapped[str] = mapped_column(String(255), nullable=False)
    variant_name: Mapped[str] = mapped_column(String(120), nullable=False)
    sku: Mapped[str] = mapped_column(String(80), nullable=False)
    image_key: Mapped[str | None] = mapped_column(String(255))
    unit_price_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # The "was" price shown on the invoice (equal to the unit price when there was no discount).
    list_price_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    line_total_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    return_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="7")
    needs_prescription: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false()
    )
    # The prescriptions table arrives with the pharmacy module, so no foreign key yet.
    prescription_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)


class OrderStatusEvent(MonthlyPartitioned, IdTimestampMixin, Base):
    __tablename__ = "order_status_events"
    __table_args__ = (
        CheckConstraint(_one_of("actor_type", ACTOR_TYPES), name="actor_type"),
        CheckConstraint(_one_of("from_status", SELLER_ORDER_STATUSES), name="from_status"),
        CheckConstraint(_one_of("to_status", SELLER_ORDER_STATUSES), name="to_status"),
        PrimaryKeyConstraint("id", "created_at"),
        BY_RANGE,
    )

    seller_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("seller_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[str | None] = mapped_column(String(24))
    to_status: Mapped[str] = mapped_column(String(24), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(10), nullable=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    note: Mapped[str | None] = mapped_column(String(300))
    # clock_timestamp, not now(): two moves in one transaction still sort in order.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        primary_key=True,
        server_default=func.clock_timestamp(),
        nullable=False,
        index=True,
    )


prepare_new_table(OrderStatusEvent.__table__)  # type: ignore[arg-type]
