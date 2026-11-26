"""HTTP endpoints only for checkout: read request, call service, return schema.

Phase: 4

Who can call: a logged in customer.
"""

from fastapi import APIRouter

from app.core.idempotency import IdempotencyKey
from app.core.rate_limit import limit
from app.modules.cart.dependencies import Shopper
from app.modules.checkout.dependencies import CheckoutSvc
from app.modules.checkout.schemas import PlaceIn, PlaceOut, QuoteIn, QuoteOut

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


@router.post("/quote", response_model=QuoteOut, summary="Price the cart for an address")
async def quote(body: QuoteIn, user: Shopper, service: CheckoutSvc) -> QuoteOut:
    await limit(f"quote:{user.id}", 120, 10 * 60)
    return await service.quote(user.id, body)


@router.post(
    "/place",
    response_model=PlaceOut,
    status_code=201,
    summary="Place the order (cash on delivery). Needs an Idempotency-Key.",
)
async def place(
    body: PlaceIn, user: Shopper, service: CheckoutSvc, idempotency_key: IdempotencyKey
) -> PlaceOut:
    await limit(f"place:{user.id}", 30, 10 * 60)
    return await service.place(user.id, body, idempotency_key)
