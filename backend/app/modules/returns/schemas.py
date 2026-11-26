"""Pydantic request and response models for returns.

Phase: 6
"""

import uuid
from datetime import datetime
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
    reference: Reference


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
