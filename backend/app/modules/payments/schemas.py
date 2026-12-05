"""Pydantic request and response models for payments.

Phase: 4
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

PaymentMethod = Literal["cod", "bkash", "nagad"]
OnlineMethod = Literal["bkash", "nagad"]
PaymentState = Literal[
    "pending",
    "collected",
    "paid",
    "failed",
    "cancelled",
    "expired",
    "review",
    "refunded",
]
ProblemKind = Literal[
    "amount_mismatch",
    "paid_after_cancel",
    "paid_twice",
    "refund_due",
    "missing_here",
    "missing_there",
    "refund_mismatch",
    "unknown_payment",
]
ProblemStatus = Literal["open", "reviewed"]


class PaymentOut(BaseModel):
    method: PaymentMethod
    status: PaymentState
    amount_poisha: int
    amount_display: str
    collected_at: datetime | None
    # online payments
    reference: str | None = None
    paid_at: datetime | None = None


class OrderPaymentOut(BaseModel):
    """Where an online order's payment stands, for its customer."""

    order_number: str
    method: PaymentMethod
    # paid: done. waiting: may still be paid. review: money arrived that a person must look at.
    # closed: the order was cancelled.
    state: Literal["paid", "waiting", "review", "closed"]
    # the last attempt, so the page can say what happened
    last_attempt: PaymentState | None
    total_display: str
    can_pay: bool
    pay_by: datetime | None
    # where to go to pay (after "pay again")
    redirect_url: str | None = None


class AdminPaymentOut(BaseModel):
    id: uuid.UUID
    order_number: str
    method: PaymentMethod
    status: PaymentState
    amount_poisha: int
    amount_display: str
    paid_poisha: int | None
    refunded_poisha: int
    reference: str | None
    provider_payment_id: str | None
    created_at: datetime
    paid_at: datetime | None


class ProblemOut(BaseModel):
    id: uuid.UUID
    kind: ProblemKind
    order_number: str | None
    method: PaymentMethod | None
    provider_payment_id: str | None
    expected_poisha: int | None
    actual_poisha: int | None
    refund_poisha: int | None
    detail: str
    status: ProblemStatus
    # the admin may send refund_poisha back through the provider
    can_refund: bool
    note: str | None
    refund_reference: str | None
    created_at: datetime
    reviewed_at: datetime | None


class ReviewProblemIn(BaseModel):
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class ReconcileOut(BaseModel):
    checked: int
    unreachable: int
    new_problems: int
