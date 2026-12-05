"""Pydantic request and response models for returns.

Phase: 6
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

RefundMethod = Literal["cash", "bkash", "nagad", "bank"]
RefundStatus = Literal["pending", "processed", "cancelled"]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
Reference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]


class RefundIn(BaseModel):
    seller_order_number: str = Field(min_length=5, max_length=28)
    order_item_id: uuid.UUID
    qty: int = Field(ge=1, le=100)
    amount_poisha: int = Field(gt=0, le=100_000_000)
    method: RefundMethod
    reason: Reason
    # The admin confirms the goods came back.
    item_returned: bool


class ProcessRefundIn(BaseModel):
    # The reference of the money sent by hand. Not used for an order paid online: the payment
    # company sends it and gives the reference.
    reference: Reference | None = None


class CancelRefundIn(BaseModel):
    reason: Reason


class RefundOut(BaseModel):
    id: uuid.UUID
    order_number: str
    seller_order_number: str
    seller_id: uuid.UUID
    order_item_id: uuid.UUID
    item_name: str
    qty: int
    amount_poisha: int
    amount_display: str
    method: RefundMethod
    status: RefundStatus
    reason: str
    reference: str | None
    created_at: datetime
    processed_at: datetime | None
    # the order was paid online: processing sends the money through the payment company
    paid_online: bool = False


ReturnStatus = Literal[
    "requested", "approved", "rejected", "pickup_booked", "received", "refunded", "closed"
]
ReturnReason = Literal["damaged", "wrong_item", "not_as_described", "size_issue", "changed_mind"]
PHOTO_MAX_BYTES = 5 * 1024 * 1024


class PhotoUploadIn(BaseModel):
    content_type: Literal["image/jpeg", "image/png"]
    size_bytes: int = Field(gt=0, le=PHOTO_MAX_BYTES)


class ReturnItemIn(BaseModel):
    order_item_id: uuid.UUID
    qty: int = Field(ge=1, le=100)


class ReturnIn(BaseModel):
    seller_order_number: str = Field(min_length=5, max_length=28)
    items: list[ReturnItemIn] = Field(min_length=1, max_length=20)
    reason: ReturnReason
    description: str = Field(default="", max_length=1000)
    photo_keys: list[Annotated[str, StringConstraints(min_length=10, max_length=255)]] = Field(
        default_factory=list, max_length=5
    )
    resolution: Literal["refund", "replacement"] = "refund"
    refund_method: RefundMethod = "bkash"


class ReturnDecisionIn(BaseModel):
    reason: Reason


class ReturnLineOut(BaseModel):
    order_item_id: uuid.UUID
    name: str
    qty: int
    refund_poisha: int
    refund_display: str


class ReturnOut(BaseModel):
    number: str
    order_number: str
    seller_order_number: str
    # The name on the order's delivery address.
    customer_name: str = ""
    shop_name: str
    status: ReturnStatus
    reason: ReturnReason
    description: str
    resolution: str
    refund_method: RefundMethod
    items: list[ReturnLineOut]
    refund_total_poisha: int
    refund_total_display: str
    decision_reason: str | None
    pickup_courier: str | None
    pickup_tracking_code: str | None
    pickup_error: str | None
    # Until then the shop decides; after it Freya does.
    seller_deadline: datetime
    created_at: datetime
    received_at: datetime | None
    photo_count: int


class ReturnSummary(BaseModel):
    """What the shop's dashboard needs about returns."""

    waiting_for_decision: int
    # Requests of the last 30 days that were not rejected (the top of the return rate).
    last_30_days: int


class ReturnDetail(ReturnOut):
    # 5 minute links.
    photo_urls: list[str]
    can_approve: bool = False
    can_reject: bool = False
    can_receive: bool = False
    can_book_pickup: bool = False


class ReturnableItem(BaseModel):
    order_item_id: uuid.UUID
    seller_order_number: str
    order_number: str
    name: str
    variant_name: str
    image_url: str | None
    delivered_at: datetime
    # Units that can still be returned.
    qty: int
    # The last day to ask (Dhaka), for each kind of reason. None: that kind is not possible.
    last_day_for_faults: date | None
    last_day_for_change_of_mind: date | None
    is_medicine: bool
