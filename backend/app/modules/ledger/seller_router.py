"""A shop's own money: balance, ledger, payouts, and moving to a plan.

Staff need the "money" permission; only the owner changes the plan.

Phase: 6
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.deps import SellerCtx
from app.api.downloads import pdf_download
from app.core.pagination import CursorPage
from app.core.rate_limit import limit as rate_limit
from app.modules.ledger.dependencies import LedgerSvc
from app.modules.ledger.schemas import (
    BalanceOut,
    EntryType,
    LedgerEntryOut,
    PayoutOut,
    SubscribeIn,
    SubscriptionOut,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("/balance", response_model=BalanceOut, summary="Total, available and pending money")
async def balance(ctx: SellerCtx, service: LedgerSvc) -> BalanceOut:
    return await service.seller_balance(ctx)


@router.get(
    "/ledger",
    response_model=CursorPage[LedgerEntryOut],
    summary="Every entry with the balance after it, newest first",
)
async def ledger(
    ctx: SellerCtx,
    service: LedgerSvc,
    type: EntryType | None = None,
    since: Annotated[date | None, Query(alias="from")] = None,
    until: Annotated[date | None, Query(alias="to")] = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[LedgerEntryOut]:
    return await service.seller_entries(
        ctx, kind=type, since=since, until=until, cursor=cursor, limit=limit
    )


@router.get("/payouts", response_model=CursorPage[PayoutOut], summary="My payouts")
async def payouts(
    ctx: SellerCtx, service: LedgerSvc, cursor: str | None = None, limit: Limit = 20
) -> CursorPage[PayoutOut]:
    return await service.seller_payouts(ctx, cursor, limit)


@router.get(
    "/payouts/{payout_id}/statement",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    summary="The statement PDF of one of my payouts",
)
async def statement(payout_id: uuid.UUID, ctx: SellerCtx, service: LedgerSvc) -> Response:
    await rate_limit(f"seller-statement:{ctx.seller_id}", 30, 10 * 60)
    name, pdf = await service.seller_statement(ctx, payout_id)
    return pdf_download(name, pdf)


@router.post(
    "/subscription",
    response_model=SubscriptionOut,
    status_code=201,
    summary="Move to a plan (its first month is charged to the balance)",
)
async def subscribe(body: SubscribeIn, ctx: SellerCtx, service: LedgerSvc) -> SubscriptionOut:
    await rate_limit(f"seller-plan:{ctx.seller_id}", 5, 60 * 60)
    return await service.subscribe(ctx, body.plan_id)
