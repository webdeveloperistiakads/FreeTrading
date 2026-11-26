"""HTTP endpoints only for orders: read request, call service, return schema.

Phase: 4

  /orders...  a logged in customer, only their own orders
  /track      public, 10 tries per IP per 10 minutes
"""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.core.pagination import CursorPage
from app.core.rate_limit import client_ip, limit
from app.modules.cart.dependencies import Shopper
from app.modules.orders.dependencies import OrdersSvc
from app.modules.orders.schemas import (
    CancelIn,
    InvoiceLinkOut,
    OrderDetail,
    OrderSummary,
    TrackIn,
    TrackOut,
)

router = APIRouter()
track_router = APIRouter()

TRACK_LIMIT = 10
TRACK_WINDOW_SECONDS = 10 * 60

# Endpoints only read the request, call the service and return a schema. No database code here.


@router.get("", response_model=CursorPage[OrderSummary], summary="My orders, newest first")
async def list_orders(
    user: Shopper,
    service: OrdersSvc,
    cursor: str | None = None,
    limit_: Annotated[int, Query(alias="limit", ge=1, le=100)] = 20,
) -> CursorPage[OrderSummary]:
    return await service.list_orders(user.id, cursor, limit_)


@router.get("/{number}", response_model=OrderDetail, summary="One order with its parcels")
async def get_order(number: str, user: Shopper, service: OrdersSvc) -> OrderDetail:
    return await service.get_order(user.id, number)


@router.post(
    "/{number}/cancel",
    response_model=OrderDetail,
    summary="Cancel a parcel or the whole order (before the courier has it)",
)
async def cancel_order(
    number: str, body: CancelIn, user: Shopper, service: OrdersSvc
) -> OrderDetail:
    return await service.cancel(user.id, number, body.reason, body.seller_order_number)


@router.get(
    "/{number}/invoice",
    response_model=InvoiceLinkOut,
    summary="A 5 minute link to the invoice PDF (built if missing)",
)
async def invoice_link(number: str, user: Shopper, service: OrdersSvc) -> InvoiceLinkOut:
    return await service.invoice_link(user.id, number)


@track_router.post("", response_model=TrackOut, summary="Track an order with its phone number")
async def track(body: TrackIn, request: Request, service: OrdersSvc) -> TrackOut:
    await limit(f"track:{client_ip(request)}", TRACK_LIMIT, TRACK_WINDOW_SECONDS)
    return await service.track(body.order_number, body.phone)
