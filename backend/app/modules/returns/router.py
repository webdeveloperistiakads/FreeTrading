"""HTTP endpoints only for returns: read request, call service, return schema.

Phase: 7

  /returns          the customer's returns
  /seller/returns   the shop decides (48 hours), books the pickup again, receives
Admin decisions are in admin_router.py.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUserDep, SellerCtx
from app.core.idempotency import IdempotencyKey
from app.core.pagination import CursorPage
from app.core.private_files import FileLink
from app.core.rate_limit import limit
from app.modules.returns.dependencies import ReturnRequests
from app.modules.returns.schemas import (
    PhotoUploadIn,
    ReturnableItem,
    ReturnDecisionIn,
    ReturnDetail,
    ReturnIn,
    ReturnOut,
    ReturnStatus,
    ReturnSummary,
)

router = APIRouter()
seller_router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.

Limit = Annotated[int, Query(alias="limit", ge=1, le=100)]


@router.post("/upload-url", response_model=FileLink, summary="A signed link for one photo")
async def upload_url(
    body: PhotoUploadIn, user: CurrentUserDep, service: ReturnRequests
) -> FileLink:
    await limit(f"return-upload:{user.id}", 40, 60 * 60)
    return await service.upload_url(user.id, body)


@router.get(
    "/returnable",
    response_model=list[ReturnableItem],
    summary="My delivered items that can still be returned",
)
async def returnable(user: CurrentUserDep, service: ReturnRequests) -> list[ReturnableItem]:
    return await service.returnable(user.id)


@router.post("", response_model=ReturnDetail, status_code=201, summary="Ask for a return")
async def create(
    body: ReturnIn, user: CurrentUserDep, service: ReturnRequests, idempotency_key: IdempotencyKey
) -> ReturnDetail:
    await limit(f"return:{user.id}", 20, 60 * 60)
    return await service.create(user.id, body, idempotency_key)


@router.get("", response_model=CursorPage[ReturnOut], summary="My returns")
async def mine(
    user: CurrentUserDep, service: ReturnRequests, cursor: str | None = None, size: Limit = 20
) -> CursorPage[ReturnOut]:
    return await service.mine(user.id, cursor, size)


@router.get("/{number}", response_model=ReturnDetail, summary="One of my returns")
async def get_mine(number: str, user: CurrentUserDep, service: ReturnRequests) -> ReturnDetail:
    return await service.get_mine(user.id, number)


@seller_router.get("", response_model=CursorPage[ReturnOut], summary="Returns of my shop")
async def seller_list(
    ctx: SellerCtx,
    service: ReturnRequests,
    status: ReturnStatus | None = None,
    cursor: str | None = None,
    size: Limit = 20,
) -> CursorPage[ReturnOut]:
    return await service.seller_list(ctx, status, cursor, size)


@seller_router.get(
    "/summary", response_model=ReturnSummary, summary="Waiting for a decision, and the last 30 days"
)
async def seller_summary(ctx: SellerCtx, service: ReturnRequests) -> ReturnSummary:
    return await service.seller_summary(ctx)


@seller_router.get("/{number}", response_model=ReturnDetail, summary="One return with photos")
async def seller_get(number: str, ctx: SellerCtx, service: ReturnRequests) -> ReturnDetail:
    return await service.seller_get(ctx, number)


@seller_router.post("/{number}/approve", response_model=ReturnDetail, summary="Approve (48 hours)")
async def approve(number: str, ctx: SellerCtx, service: ReturnRequests) -> ReturnDetail:
    return await service.seller_decide(ctx, number, True)


@seller_router.post("/{number}/reject", response_model=ReturnDetail, summary="Reject (48 hours)")
async def reject(
    number: str, body: ReturnDecisionIn, ctx: SellerCtx, service: ReturnRequests
) -> ReturnDetail:
    return await service.seller_decide(ctx, number, False, body.reason)


@seller_router.post(
    "/{number}/book-pickup", response_model=ReturnDetail, summary="Book the pickup again"
)
async def book_pickup(number: str, ctx: SellerCtx, service: ReturnRequests) -> ReturnDetail:
    return await service.seller_book_pickup(ctx, number)


@seller_router.post(
    "/{number}/received",
    response_model=ReturnDetail,
    summary="The goods arrived: stock back, refund made",
)
async def received(number: str, ctx: SellerCtx, service: ReturnRequests) -> ReturnDetail:
    return await service.seller_receive(ctx, number)
