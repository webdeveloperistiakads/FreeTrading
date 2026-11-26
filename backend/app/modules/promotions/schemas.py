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


class FlashSaleOut(BaseModel):
    id: uuid.UUID
    title: str
    starts_at: datetime
    ends_at: datetime
    items: list[FlashPrice]
