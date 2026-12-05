"""Pydantic request and response models for checkout.

Phase: 4

Money is integer poisha (`*_poisha`) with a ready to show text next to it (`*_display`).
"""

import uuid
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

DeliveryZone = Literal["inside_dhaka", "outside_dhaka"]
ProblemCode = Literal[
    "price_changed",
    "out_of_stock",
    "inactive",
    "needs_prescription",
    "sold_out",
    "flash_limit",
    "coupon_invalid",
]
# These stop the order. price_changed and coupon_invalid only inform: the total already shows it.
BLOCKING: frozenset[str] = frozenset(
    {"out_of_stock", "inactive", "needs_prescription", "sold_out", "flash_limit"}
)

CouponCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class QuoteAddress(BaseModel):
    """An address that is not saved yet, or only a delivery zone (the cart's estimate)."""

    district_id: uuid.UUID | None = None
    upazila_id: uuid.UUID | None = None
    area: str = Field(default="", max_length=80)
    delivery_zone: DeliveryZone | None = None

    @model_validator(mode="after")
    def _enough(self) -> Self:
        if self.district_id is None and self.delivery_zone is None:
            raise ValueError("Give district_id or delivery_zone.")
        return self


class QuoteIn(BaseModel):
    address_id: uuid.UUID | None = None
    address: QuoteAddress | None = None
    coupon_code: CouponCode | None = None
    # Only these cart items (the ones ticked in the cart). Without it, the whole cart.
    item_ids: list[uuid.UUID] | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def _one_address(self) -> Self:
        if (self.address_id is None) == (self.address is None):
            raise ValueError("Give address_id or address (one of them).")
        return self


class PlaceIn(BaseModel):
    address_id: uuid.UUID
    coupon_code: CouponCode | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    # The total the customer saw. A different total is refused with the new quote.
    expected_total_poisha: int = Field(ge=0)
    item_ids: list[uuid.UUID] | None = Field(default=None, min_length=1, max_length=100)
    # bkash and nagad need online payments to be switched on (else 404 payment_method_unavailable)
    payment_method: Literal["cod", "bkash", "nagad"] = "cod"


class Problem(BaseModel):
    code: ProblemCode
    message: str
    item_id: uuid.UUID | None = None
    variant_id: uuid.UUID | None = None
    old_price_poisha: int | None = None
    new_price_poisha: int | None = None
    available: int | None = None
    blocking: bool


class QuoteLine(BaseModel):
    item_id: uuid.UUID
    variant_id: uuid.UUID
    product_id: uuid.UUID
    product_slug: str
    product_name: str
    variant_name: str
    image_url: str | None
    seller_id: uuid.UUID
    qty: int
    unit_price_poisha: int
    unit_price_display: str
    list_price_poisha: int
    line_total_poisha: int
    line_total_display: str
    needs_prescription: bool


class QuoteGroup(BaseModel):
    seller_id: uuid.UUID
    seller_slug: str
    seller_name: str
    subtotal_poisha: int
    subtotal_display: str
    discount_poisha: int
    lines: list[QuoteLine]


class CouponOut(BaseModel):
    code: str
    applied: bool
    message: str


class QuoteOut(BaseModel):
    groups: list[QuoteGroup]
    delivery_zone: DeliveryZone
    subtotal_poisha: int
    subtotal_display: str
    delivery_fee_poisha: int
    delivery_fee_display: str
    discount_poisha: int
    discount_display: str
    total_poisha: int
    total_display: str
    coupon: CouponOut | None
    problems: list[Problem]
    can_place: bool


class PlaceOut(BaseModel):
    order_number: str
    status: str
    total_poisha: int
    total_display: str
    seller_order_numbers: list[str]
    payment_method: Literal["cod", "bkash", "nagad"] = "cod"
    # online orders: where the customer goes to pay (None: use "pay again" on the order)
    redirect_url: str | None = None
