"""Admin: orders. Support may search and read; only an admin moves or cancels.

Phase: 6
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import may
from app.core.pagination import CursorPage
from app.modules.admin.schemas import Staff
from app.modules.orders.dependencies import OrdersSvc
from app.modules.orders.schemas import (
    AdminCancelIn,
    AdminMoveIn,
    AdminOrderDetail,
    AdminOrderRow,
    OrderDetail,
    OrderStatus,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Limit = Annotated[int, Query(ge=1, le=100)]


@router.get(
    "/orders", response_model=CursorPage[AdminOrderRow], summary="Search by order number or phone"
)
async def orders(
    staff: Annotated[Staff, may("orders")],
    service: OrdersSvc,
    status: OrderStatus | None = None,
    q: Annotated[str | None, Query(max_length=40)] = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[AdminOrderRow]:
    return await service.admin_list(status, q, cursor, limit)


@router.get("/orders/{number}", response_model=AdminOrderDetail, summary="One order")
async def order(
    number: str, staff: Annotated[Staff, may("orders")], service: OrdersSvc
) -> AdminOrderDetail:
    return await service.admin_get(number)


@router.post(
    "/orders/{number}/cancel",
    response_model=AdminOrderDetail,
    summary="Cancel an order or one parcel (before the courier has it)",
)
async def cancel(
    number: str,
    body: AdminCancelIn,
    staff: Annotated[Staff, may("orders", "approve")],
    service: OrdersSvc,
) -> AdminOrderDetail:
    return await service.admin_cancel(number, body.reason, body.seller_order_number, staff)


@router.post(
    "/seller-orders/{number}/status",
    response_model=OrderDetail,
    summary="Move a parcel to its next status, with the reason",
)
async def move_seller_order(
    number: str,
    body: AdminMoveIn,
    staff: Annotated[Staff, may("orders", "edit")],
    service: OrdersSvc,
) -> OrderDetail:
    return await service.move_status(
        number,
        body.status,
        actor_type="admin",
        actor_id=staff.user_id,
        note=body.note,
        courier_name=body.courier_name,
        tracking_code=body.tracking_code,
        ip=staff.ip,
    )
