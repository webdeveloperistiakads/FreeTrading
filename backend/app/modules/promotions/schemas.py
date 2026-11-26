"""Pydantic request and response models for promotions.

Phase: 3
"""

import uuid
from datetime import datetime

from pydantic import BaseModel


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
