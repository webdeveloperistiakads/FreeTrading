"""HTTP endpoints only for admin: read request, call service, return schema.

Phase: 2 (ping), 6 (the rest)
"""

from fastapi import APIRouter, Request

from app.api.deps import AdminUser
from app.core.rate_limit import client_ip
from app.modules.orders.dependencies import OrdersSvc
from app.modules.orders.schemas import MoveStatusIn, OrderDetail

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.
# No database code here.


@router.get("/ping", summary="Check that I am an admin (more admin routes arrive in Phase 6)")
async def ping(user: AdminUser) -> dict[str, str]:
    return {"status": "ok", "role": "admin", "user_id": str(user.id)}


@router.post(
    "/seller-orders/{number}/status",
    response_model=OrderDetail,
    summary="Move a parcel to its next status (until shops and couriers can, in Phase 5)",
)
async def move_seller_order(
    number: str, body: MoveStatusIn, user: AdminUser, request: Request, service: OrdersSvc
) -> OrderDetail:
    return await service.move_status(
        number,
        body.status,
        actor_type="admin",
        actor_id=user.id,
        note=body.note,
        courier_name=body.courier_name,
        tracking_code=body.tracking_code,
        ip=client_ip(request),
    )
