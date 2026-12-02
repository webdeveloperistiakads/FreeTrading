"""HTTP endpoints of a shop's orders (/seller/orders) and the dashboard figures (/seller/stats).

Phase: 5

Who can call: a member of a shop. The service limits everything to that shop and checks the
"orders" permission. Another shop's order number answers 404.
"""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.deps import SellerCtx
from app.core.pagination import CursorPage
from app.core.rate_limit import client_ip
from app.modules.orders.dependencies import OrdersSvc
from app.modules.orders.schemas import (
    SellerCancelIn,
    SellerOrderDetail,
    SellerOrderStatus,
    SellerOrderSummary,
    SellerStats,
)
from app.modules.shipping.dependencies import ShipmentsSvc

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


async def _with_shipment(
    detail: SellerOrderDetail, ctx: SellerCtx, shipments: ShipmentsSvc
) -> SellerOrderDetail:
    shipment = await shipments.summary(ctx.seller_id, detail.number)
    return detail.model_copy(update={"shipment": shipment})


@router.get("/stats", response_model=SellerStats, summary="Today and the last 30 days")
async def stats(ctx: SellerCtx, service: OrdersSvc) -> SellerStats:
    return await service.seller_stats(ctx)


@router.get(
    "/orders",
    response_model=CursorPage[SellerOrderSummary],
    summary="My shop's orders, newest first",
)
async def list_orders(
    ctx: SellerCtx,
    service: OrdersSvc,
    status: Annotated[
        list[SellerOrderStatus] | None,
        Query(description="One or more statuses, for example status=confirmed&status=packed."),
    ] = None,
    q: Annotated[
        str | None,
        Query(max_length=60, description="Words in the order number or the customer's name."),
    ] = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[SellerOrderSummary]:
    return await service.seller_list(ctx, status, cursor, limit, q)


@router.get("/orders/{number}", response_model=SellerOrderDetail, summary="One of my orders")
async def get_order(
    number: str, ctx: SellerCtx, service: OrdersSvc, shipments: ShipmentsSvc
) -> SellerOrderDetail:
    return await _with_shipment(await service.seller_get(ctx, number), ctx, shipments)


@router.post(
    "/orders/{number}/confirm", response_model=SellerOrderDetail, summary="Accept the order"
)
async def confirm(
    number: str, ctx: SellerCtx, service: OrdersSvc, shipments: ShipmentsSvc
) -> SellerOrderDetail:
    return await _with_shipment(await service.seller_move(ctx, number, "confirm"), ctx, shipments)


@router.post("/orders/{number}/pack", response_model=SellerOrderDetail, summary="Mark it packed")
async def pack(
    number: str, ctx: SellerCtx, service: OrdersSvc, shipments: ShipmentsSvc
) -> SellerOrderDetail:
    return await _with_shipment(await service.seller_move(ctx, number, "pack"), ctx, shipments)


@router.post(
    "/orders/{number}/cancel",
    response_model=SellerOrderDetail,
    summary="Cancel (before the courier has it)",
)
async def cancel(
    number: str,
    body: SellerCancelIn,
    request: Request,
    ctx: SellerCtx,
    service: OrdersSvc,
    shipments: ShipmentsSvc,
) -> SellerOrderDetail:
    detail = await service.seller_move(ctx, number, "cancel", body.reason, client_ip(request))
    return await _with_shipment(detail, ctx, shipments)
