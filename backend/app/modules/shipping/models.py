"""SQLAlchemy tables for shipping: delivery zones, shipments and their history.

Phase: 1 (zones), 5 (shipments)
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    PrimaryKeyConstraint,
    String,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin
from app.core.partitions import BY_RANGE, MonthlyPartitioned, prepare_new_table
from app.integrations.couriers.base import COURIER_STATUSES

COURIERS = ("pathao", "steadfast", "redx", "manual")
# booking: asked for · sending: the task is talking to the courier · booked: waiting for pickup
SHIPMENT_STATUSES = (
    "booking",
    "sending",
    "booked",
    "booking_failed",
    "picked",
    "in_transit",
    "out_for_delivery",
    "delivered",
    "failed",
    "returned",
    "cancelled",
)
# The courier still has something to tell us about these.
OPEN_STATUSES = ("booked", "picked", "in_transit", "out_for_delivery", "failed")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class DeliveryZone(IdTimestampMixin, Base):
    __tablename__ = "delivery_zones"
    __table_args__ = (
        CheckConstraint("key IN ('inside_dhaka', 'outside_dhaka')", name="key_valid"),
        CheckConstraint("fee_poisha >= 0", name="fee_not_negative"),
    )

    key: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    fee_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())


class Shipment(IdTimestampMixin, Base):
    __tablename__ = "shipments"
    __table_args__ = (
        CheckConstraint("cod_amount_poisha >= 0", name="cod_not_negative"),
        CheckConstraint(_one_of("courier", COURIERS), name="courier"),
        CheckConstraint(_one_of("status", SHIPMENT_STATUSES), name="status"),
    )

    seller_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("seller_orders.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    courier: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    consignment_id: Mapped[str | None] = mapped_column(String(80), index=True)
    tracking_code: Mapped[str | None] = mapped_column(String(80), index=True)
    label_key: Mapped[str | None] = mapped_column(String(255))
    cod_amount_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    delivery_charge_poisha: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="0"
    )
    weight_grams: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(
        String(18), nullable=False, server_default="booking", index=True
    )
    error: Mapped[str | None] = mapped_column(String(500))
    booked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    picked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When the courier last told us something (the polling job looks at this).
    last_update_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )


class ShipmentEvent(MonthlyPartitioned, IdTimestampMixin, Base):
    __tablename__ = "shipment_events"
    __table_args__ = (
        CheckConstraint(_one_of("status", (*COURIER_STATUSES, "other")), name="status"),
        PrimaryKeyConstraint("id", "created_at"),
        BY_RANGE,
    )

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # Our status, or "other" for a provider message that moves nothing.
    status: Mapped[str] = mapped_column(String(18), nullable=False)
    raw: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.clock_timestamp(), index=True
    )


prepare_new_table(ShipmentEvent.__table__)  # type: ignore[arg-type]
