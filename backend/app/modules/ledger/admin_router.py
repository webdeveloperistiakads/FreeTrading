"""Admin: a shop's money and the payouts. Admins only.

Phase: 6
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import may
from app.core.idempotency import IdempotencyKey
from app.core.pagination import CursorPage
from app.modules.admin.schemas import Staff
from app.modules.ledger.dependencies import LedgerSvc
from app.modules.ledger.schemas import (
    AdjustmentIn,
    BalanceOut,
    EntryType,
    FailedIn,
    LedgerEntryOut,
    PaidIn,
    PayoutOut,
    PayoutRunOut,
    PayoutStatus,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("/sellers/{seller_id}/balance", response_model=BalanceOut, summary="A shop's balance")
async def balance(
    seller_id: uuid.UUID, staff: Annotated[Staff, may("sellers")], service: LedgerSvc
) -> BalanceOut:
    return await service.balance(seller_id)


@router.get(
    "/sellers/{seller_id}/ledger",
    response_model=CursorPage[LedgerEntryOut],
    summary="A shop's ledger, newest first",
)
async def ledger(
    seller_id: uuid.UUID,
    staff: Annotated[Staff, may("sellers")],
    service: LedgerSvc,
    type: EntryType | None = None,
    since: Annotated[date | None, Query(alias="from")] = None,
    until: Annotated[date | None, Query(alias="to")] = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[LedgerEntryOut]:
    return await service.entries(
        seller_id, kind=type, since=since, until=until, cursor=cursor, limit=limit
    )


@router.post(
    "/sellers/{seller_id}/adjustments",
    response_model=BalanceOut,
    status_code=201,
    summary="Correct a shop's balance with a new entry (a note is required)",
)
async def adjust(
    seller_id: uuid.UUID,
    body: AdjustmentIn,
    staff: Annotated[Staff, may("payouts", "approve")],
    service: LedgerSvc,
    idempotency_key: IdempotencyKey,
) -> BalanceOut:
    return await service.adjust(seller_id, body, staff, idempotency_key)


@router.get("/payouts", response_model=CursorPage[PayoutOut], summary="Payouts, newest first")
async def payouts(
    staff: Annotated[Staff, may("payouts")],
    service: LedgerSvc,
    status: PayoutStatus | None = None,
    seller_id: uuid.UUID | None = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[PayoutOut]:
    return await service.list_payouts(status, seller_id, cursor, limit)


@router.post(
    "/payouts/run",
    response_model=PayoutRunOut,
    summary="Make today's payouts now (a second run creates nothing)",
)
async def run_payouts(
    staff: Annotated[Staff, may("payouts", "approve", step_up=True)], service: LedgerSvc
) -> PayoutRunOut:
    return await service.run_payouts(staff)


@router.get("/payouts/{payout_id}", response_model=PayoutOut, summary="One payout")
async def payout(
    payout_id: uuid.UUID, staff: Annotated[Staff, may("payouts")], service: LedgerSvc
) -> PayoutOut:
    return await service.get_payout(payout_id)


@router.post("/payouts/{payout_id}/processing", response_model=PayoutOut, summary="Being paid")
async def processing(
    payout_id: uuid.UUID, staff: Annotated[Staff, may("payouts", "approve")], service: LedgerSvc
) -> PayoutOut:
    return await service.mark_processing(payout_id, staff)


@router.post(
    "/payouts/{payout_id}/paid",
    response_model=PayoutOut,
    summary="Paid by hand, with the reference",
)
async def paid(
    payout_id: uuid.UUID,
    body: PaidIn,
    staff: Annotated[Staff, may("payouts", "approve")],
    service: LedgerSvc,
) -> PayoutOut:
    return await service.mark_paid(payout_id, body.reference, staff)


@router.post(
    "/payouts/{payout_id}/failed",
    response_model=PayoutOut,
    summary="Did not go through: the money returns",
)
async def failed(
    payout_id: uuid.UUID,
    body: FailedIn,
    staff: Annotated[Staff, may("payouts", "approve")],
    service: LedgerSvc,
) -> PayoutOut:
    return await service.mark_failed(payout_id, body.reason, staff)
