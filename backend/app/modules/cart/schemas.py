"""Pydantic request and response models for cart.

Phase: 4

Money is integer poisha (`*_poisha`) with a ready to show text next to it (`*_display`).
"""

import uuid
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

WarningCode = Literal["inactive", "out_of_stock", "price_changed", "flash_limit"]


@dataclass(frozen=True)
class CartLineRef:
    """One stored line, as checkout reads it."""

    item_id: uuid.UUID
    variant_id: uuid.UUID
    qty: int
    price_at_add_poisha: int


class AddItemIn(BaseModel):
    variant_id: uuid.UUID
    qty: int = Field(default=1, ge=1, le=10)


class UpdateItemIn(BaseModel):
    qty: int = Field(ge=1, le=10)


class CartWarning(BaseModel):
    code: WarningCode
    message: str


class CartItemOut(BaseModel):
    id: uuid.UUID
    variant_id: uuid.UUID
    product_id: uuid.UUID
    product_slug: str
    product_name: str
    variant_name: str
    image_url: str | None
    qty: int
    unit_price_poisha: int
    unit_price_display: str
    price_at_add_poisha: int
    line_total_poisha: int
    line_total_display: str
    # Units that can be bought right now, and the most this line may be set to.
    available: int
    max_qty: int
    needs_prescription: bool
    warnings: list[CartWarning]


class CartSellerGroup(BaseModel):
    seller_id: uuid.UUID
    seller_slug: str
    seller_name: str
    subtotal_poisha: int
    subtotal_display: str
    items: list[CartItemOut]


class CartOut(BaseModel):
    groups: list[CartSellerGroup]
    item_count: int
    subtotal_poisha: int
    subtotal_display: str
