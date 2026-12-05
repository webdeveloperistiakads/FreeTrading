"""Admin: refunds. Support may read them; only an admin creates, pays or cancels one.

Phase: 6
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import may
from app.core.idempotency import IdempotencyKey
from app.core.pagination import CursorPage
from app.modules.admin.schemas import Staff
from app.modules.returns.dependencies import ReturnRequests, ReturnsSvc
from app.modules.returns.schemas import (
    CancelRefundIn,
    ProcessRefundIn,
    RefundIn,
    RefundOut,
    RefundStatus,
    ReturnDecisionIn,
    ReturnDetail,
    ReturnOut,
    ReturnStatus,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("/refunds", response_model=CursorPage[RefundOut], summary="Refunds, newest first")
async def refunds(
    staff: Annotated[Staff, may("orders")],
    service: ReturnsSvc,
    status: RefundStatus | None = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[RefundOut]:
    return await service.page(status, cursor, limit)


@router.get("/refunds/{refund_id}", response_model=RefundOut, summary="One refund")
async def refund(
    refund_id: uuid.UUID, staff: Annotated[Staff, may("orders")], service: ReturnsSvc
) -> RefundOut:
    return await service.get(refund_id)


@router.post(
    "/refunds",
    response_model=RefundOut,
    status_code=201,
    summary="Decide a refund for a delivered item that came back",
)
async def create(
    body: RefundIn,
    staff: Annotated[Staff, may("returns", "approve")],
    service: ReturnsSvc,
    idempotency_key: IdempotencyKey,
) -> RefundOut:
    return await service.create(body, staff, idempotency_key)


@router.post(
    "/refunds/{refund_id}/process",
    response_model=RefundOut,
    summary="The money was sent: charge the shop's ledger",
)
async def process(
    refund_id: uuid.UUID,
    body: ProcessRefundIn,
    staff: Annotated[Staff, may("returns", "approve")],
    service: ReturnsSvc,
) -> RefundOut:
    return await service.process(refund_id, body.reference, staff)


@router.post("/refunds/{refund_id}/cancel", response_model=RefundOut, summary="It will not be paid")
async def cancel(
    refund_id: uuid.UUID,
    body: CancelRefundIn,
    staff: Annotated[Staff, may("returns", "approve")],
    service: ReturnsSvc,
) -> RefundOut:
    return await service.cancel(refund_id, body.reason, staff)


@router.get("/returns", response_model=CursorPage[ReturnOut], summary="Returns (overdue: yours)")
async def returns(
    staff: Annotated[Staff, may("returns")],
    service: ReturnRequests,
    status: ReturnStatus | None = None,
    overdue: bool = False,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[ReturnOut]:
    return await service.admin_list(status, overdue, cursor, limit)


@router.get("/returns/{number}", response_model=ReturnDetail, summary="One return with photos")
async def one_return(
    number: str, staff: Annotated[Staff, may("returns")], service: ReturnRequests
) -> ReturnDetail:
    return await service.admin_get(number)


@router.post(
    "/returns/{number}/approve",
    response_model=ReturnDetail,
    summary="Approve, once the shop's 48 hours are over",
)
async def approve_return(
    number: str, staff: Annotated[Staff, may("returns", "approve")], service: ReturnRequests
) -> ReturnDetail:
    return await service.admin_decide(number, staff, True)


@router.post(
    "/returns/{number}/reject",
    response_model=ReturnDetail,
    summary="Reject, once the shop's 48 hours are over",
)
async def reject_return(
    number: str,
    body: ReturnDecisionIn,
    staff: Annotated[Staff, may("returns", "approve")],
    service: ReturnRequests,
) -> ReturnDetail:
    return await service.admin_decide(number, staff, False, body.reason)


@router.post("/returns/{number}/received", response_model=ReturnDetail, summary="Goods arrived")
async def receive_return(
    number: str, staff: Annotated[Staff, may("returns", "approve")], service: ReturnRequests
) -> ReturnDetail:
    return await service.admin_receive(number, staff)
