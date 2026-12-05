"""HTTP endpoints only for payments: read request, call service, return schema.

Phase: 10

Who can call: a logged in customer, for their own orders. 404 payment_method_unavailable while
online payments are switched off.
"""

from fastapi import APIRouter

from app.core.rate_limit import limit
from app.modules.cart.dependencies import Shopper
from app.modules.payments.online_dependencies import OnlinePayments
from app.modules.payments.schemas import OrderPaymentOut

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


@router.post(
    "/{number}/return",
    response_model=OrderPaymentOut,
    summary="Back from the payment page: ask the payment company what happened",
)
async def returned(number: str, user: Shopper, service: OnlinePayments) -> OrderPaymentOut:
    await limit(f"payment_check:{user.id}", 60, 10 * 60)
    return await service.check_return(user.id, number)


@router.post(
    "/{number}/retry",
    response_model=OrderPaymentOut,
    summary="Pay again (while the order is still held)",
)
async def retry(number: str, user: Shopper, service: OnlinePayments) -> OrderPaymentOut:
    await limit(f"payment_retry:{user.id}", 10, 10 * 60)
    return await service.retry(user.id, number)
