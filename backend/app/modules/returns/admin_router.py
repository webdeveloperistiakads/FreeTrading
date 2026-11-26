"""Admin: refunds. Support may read them; only an admin creates, pays or cancels one.

Phase: 6
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import AdminStaff, ReadingStaff
from app.core.idempotency import IdempotencyKey
from app.core.pagination import CursorPage
from app.modules.returns.dependencies import ReturnsSvc
from app.modules.returns.schemas import (
    CancelRefundIn,
    ProcessRefundIn,
    RefundIn,
    RefundOut,
    RefundStatus,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("/refunds", response_model=CursorPage[RefundOut], summary="Refunds, newest first")
async def refunds(
    staff: ReadingStaff,
    service: ReturnsSvc,
    status: RefundStatus | None = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[RefundOut]:
    return await service.page(status, cursor, limit)


@router.get("/refunds/{refund_id}", response_model=RefundOut, summary="One refund")
async def refund(refund_id: uuid.UUID, staff: ReadingStaff, service: ReturnsSvc) -> RefundOut:
    return await service.get(refund_id)


@router.post(
    "/refunds",
    response_model=RefundOut,
    status_code=201,
    summary="Decide a refund for a delivered item that came back",
)
async def create(
    body: RefundIn, staff: AdminStaff, service: ReturnsSvc, idempotency_key: IdempotencyKey
) -> RefundOut:
    return await service.create(body, staff, idempotency_key)


@router.post(
    "/refunds/{refund_id}/process",
    response_model=RefundOut,
    summary="The money was sent: charge the shop's ledger",
)
async def process(
    refund_id: uuid.UUID, body: ProcessRefundIn, staff: AdminStaff, service: ReturnsSvc
) -> RefundOut:
    return await service.process(refund_id, body.reference, staff)


@router.post("/refunds/{refund_id}/cancel", response_model=RefundOut, summary="It will not be paid")
async def cancel(
    refund_id: uuid.UUID, body: CancelRefundIn, staff: AdminStaff, service: ReturnsSvc
) -> RefundOut:
    return await service.cancel(refund_id, body.reason, staff)
