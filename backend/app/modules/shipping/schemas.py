"""Pydantic request and response models for shipping.

Phase: 5
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

CourierName = Literal["pathao", "steadfast", "redx", "manual"]
# as shown to people: on the order, in texts and on the label
COURIER_LABELS = {
    "pathao": "Pathao",
    "steadfast": "Steadfast",
    "redx": "RedX",
    "manual": "Own delivery",
}
ShipmentStatus = Literal[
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
]


class BookCourierIn(BaseModel):
    courier: CourierName
    # Without it the weight of the products is used.
    weight_grams: int | None = Field(default=None, ge=1, le=50_000)
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None


class ShipmentOut(BaseModel):
    courier: CourierName
    status: ShipmentStatus
    consignment_id: str | None
    tracking_code: str | None
    cod_amount_poisha: int
    cod_amount_display: str
    delivery_charge_poisha: int
    weight_grams: int
    error: str | None
    booked_at: datetime | None
    picked_at: datetime | None
    delivered_at: datetime | None
    has_label: bool
    # The courier's public page for this parcel, when it has one that needs only the code.
    tracking_url: str | None = None


class LabelLinkOut(BaseModel):
    url: str
    expires_in_seconds: int


class WebhookOk(BaseModel):
    ok: bool = True


class ShipmentRef(BaseModel):
    shipment_id: uuid.UUID


class BookingCost(BaseModel):
    courier: str
    delivery_charge_poisha: int
