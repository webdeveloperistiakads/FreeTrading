"""Pydantic request and response models for ledger.

Phase: 6
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

EntryType = Literal[
    "sale", "commission", "delivery_fee", "refund", "adjustment", "payout", "subscription_fee"
]
PayoutStatus = Literal["pending", "processing", "paid", "failed"]
Reference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class LedgerEntryOut(BaseModel):
    id: uuid.UUID
    type: EntryType
    amount_poisha: int
    amount_display: str
    # The shop's balance after this entry.
    balance_after_poisha: int
    balance_after_display: str
    available_at: datetime
    is_available: bool
    note: str | None
    order_number: str | None
    # Set on the two entries of a refunded return (FT-R-...).
    return_number: str | None = None
    created_at: datetime


class BalanceOut(BaseModel):
    total_poisha: int
    total_display: str
    # Can be paid out now. Below zero after a refund that was larger than what is owed.
    available_poisha: int
    available_display: str
    # Delivered, but still inside the return window.
    pending_poisha: int
    pending_display: str
    minimum_payout_poisha: int
    minimum_payout_display: str
    # Orders not yet delivered: what the shop will have after commission when they are.
    on_the_way_poisha: int = 0
    on_the_way_display: str = "Tk 0"
    on_the_way_orders: int = 0
    # The weekly payout run: its day (for example "sunday") and the date of the next one.
    payout_weekday: str = ""
    next_payout_date: date | None = None


class PayoutOut(BaseModel):
    id: uuid.UUID
    amount_poisha: int
    amount_display: str
    method: str
    account_name: str
    # Masked for the shop; the admin sees the full number to pay by hand.
    account_number: str
    bank_name: str | None
    branch: str | None
    routing_number: str | None
    status: PayoutStatus
    reference: str | None
    failure_reason: str | None
    run_date: date
    paid_at: datetime | None
    created_at: datetime
    seller_id: uuid.UUID
    shop_name: str
    # The shop can download a statement PDF of this payout.
    has_statement: bool = False


class PayoutRunOut(BaseModel):
    run_date: date
    created: int
    total_poisha: int
    total_display: str
    payout_ids: list[uuid.UUID]


class PaidIn(BaseModel):
    reference: Reference


class FailedIn(BaseModel):
    reason: Reason


class AdjustmentIn(BaseModel):
    # Positive gives the shop money, negative takes it away.
    amount_poisha: int = Field(ge=-100_000_000, le=100_000_000)
    note: Reason


class SubscribeIn(BaseModel):
    plan_id: uuid.UUID


class SubscriptionOut(BaseModel):
    plan_id: uuid.UUID
    plan_name: str
    starts_at: datetime
    ends_at: datetime
    status: str
    fee_charged_poisha: int
    fee_charged_display: str
