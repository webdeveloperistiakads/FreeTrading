"""FastAPI dependencies specific to shipping.

Phase: 5
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.service import ShipmentsService, ShippingService


def build_shipping_service(session: AsyncSession) -> ShippingService:
    return ShippingService(ShippingRepository(session))


def get_shipping_service(session: DbSession) -> ShippingService:
    return build_shipping_service(session)


def build_shipments_service(session: AsyncSession) -> ShipmentsService:
    from app.modules.catalog.dependencies import build_catalog_service
    from app.modules.orders.dependencies import build_orders_service
    from app.modules.sellers.dependencies import build_seller_accounts
    from app.modules.sellers.repository import SellersRepository
    from app.modules.sellers.service import SellersService

    return ShipmentsService(
        ShippingRepository(session),
        build_orders_service(session),
        SellersService(SellersRepository(session)),
        build_catalog_service(session),
        build_seller_accounts(session),
    )


def get_shipments_service(session: DbSession) -> ShipmentsService:
    return build_shipments_service(session)


ShipmentsSvc = Annotated[ShipmentsService, Depends(get_shipments_service)]
