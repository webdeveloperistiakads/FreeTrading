"""FastAPI dependencies specific to checkout.

Phase: 4
"""

from typing import Annotated

from fastapi import Depends

from app.api.deps import DbSession
from app.modules.cart.dependencies import build_cart_service
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.checkout.service import CheckoutService
from app.modules.locations.dependencies import build_locations_service
from app.modules.orders.dependencies import build_orders_service
from app.modules.payments.online_dependencies import build_online_payments
from app.modules.pharmacy.dependencies import build_pharmacy_service
from app.modules.promotions.dependencies import build_promotions_service
from app.modules.sellers.dependencies import build_seller_accounts, build_sellers_service
from app.modules.shipping.dependencies import build_shipping_service
from app.modules.users.dependencies import build_users_service


def get_checkout_service(session: DbSession) -> CheckoutService:
    locations = build_locations_service(session)
    return CheckoutService(
        session,
        build_cart_service(session),
        build_catalog_service(session),
        build_promotions_service(session),
        build_shipping_service(session),
        build_sellers_service(session),
        build_users_service(session),
        locations,
        build_pharmacy_service(session),
        build_orders_service(session),
        build_seller_accounts(session),
        build_online_payments(session),
    )


CheckoutSvc = Annotated[CheckoutService, Depends(get_checkout_service)]
