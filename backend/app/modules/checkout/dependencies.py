"""FastAPI dependencies specific to checkout.

Phase: 4
"""

from typing import Annotated

from fastapi import Depends

from app.api.deps import DbSession
from app.modules.cart.dependencies import build_cart_service
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.checkout.service import CheckoutService
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.notifications.repository import NotificationsRepository
from app.modules.notifications.service import NotificationsService
from app.modules.orders.dependencies import build_orders_service
from app.modules.pharmacy.service import PharmacyService
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.service import PromotionsService
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.service import SellersService
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.service import ShippingService
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService


def get_checkout_service(session: DbSession) -> CheckoutService:
    locations = LocationsService(LocationsRepository(session))
    return CheckoutService(
        session,
        build_cart_service(session),
        build_catalog_service(session),
        PromotionsService(PromotionsRepository(session)),
        ShippingService(ShippingRepository(session)),
        SellersService(SellersRepository(session)),
        UsersService(UsersRepository(session), locations),
        locations,
        PharmacyService(),
        build_orders_service(session),
        NotificationsService(NotificationsRepository(session)),
    )


CheckoutSvc = Annotated[CheckoutService, Depends(get_checkout_service)]
