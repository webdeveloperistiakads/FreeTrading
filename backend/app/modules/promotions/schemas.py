"""Pydantic request and response models for promotions.

Phase: 3
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field


class FlashPrice(BaseModel):
    """The flash sale price of one variant."""

    variant_id: uuid.UUID
    sale_price_poisha: int
    stock_limit: int
    sold: int
    per_user_limit: int

    @property
    def left(self) -> int:
        return max(0, self.stock_limit - self.sold)


class FlashOffer(BaseModel):
    """The running flash sale offer of one variant, sold out or not."""

    item_id: uuid.UUID
    variant_id: uuid.UUID
    sale_price_poisha: int
    left: int
    per_user_limit: int


class CouponQuote(BaseModel):
    coupon_id: uuid.UUID
    code: str
    discount_poisha: int
    # The discount shared over the shops it applies to.
    by_seller: dict[uuid.UUID, int]


class FlashSaleOut(BaseModel):
    id: uuid.UUID
    title: str
    starts_at: datetime
    ends_at: datetime
    items: list[FlashPrice]


class FlashItemIn(BaseModel):
    variant_id: uuid.UUID
    sale_price_poisha: int = Field(gt=0, le=1_000_000_000)
    stock_limit: int = Field(ge=1, le=100_000)
    per_user_limit: int = Field(default=3, ge=1, le=100)


class FlashSaleIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    is_active: bool = True
    items: list[FlashItemIn] = Field(max_length=200)


class FlashItemAdminOut(FlashItemIn):
    sold: int


class FlashSaleAdminOut(BaseModel):
    id: uuid.UUID
    title: str
    starts_at: datetime
    ends_at: datetime
    is_active: bool
    items: list[FlashItemAdminOut]


class CouponIn(BaseModel):
    code: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    type: Literal["percent", "fixed"]
    # percent: 1 to 100. fixed: poisha.
    value: int = Field(gt=0, le=100_000_000)
    min_order_poisha: int = Field(default=0, ge=0)
    max_discount_poisha: int | None = Field(default=None, gt=0)
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    usage_limit: int | None = Field(default=None, ge=1)
    per_user_limit: int = Field(default=1, ge=1, le=100)
    seller_id: uuid.UUID | None = None
    is_active: bool = True


class CouponAdminOut(CouponIn):
    id: uuid.UUID
    used: int
