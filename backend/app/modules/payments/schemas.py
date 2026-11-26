"""Pydantic request and response models for payments.

Phase: 4
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class PaymentOut(BaseModel):
    method: Literal["cod", "bkash", "nagad"]
    status: Literal["pending", "collected", "failed", "refunded"]
    amount_poisha: int
    amount_display: str
    collected_at: datetime | None
