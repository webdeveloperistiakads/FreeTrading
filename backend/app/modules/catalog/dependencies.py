"""FastAPI dependencies specific to catalog.

Phase: 3
"""

from typing import Annotated

from fastapi import Depends

from app.core.database import DbSession
from app.modules.catalog.admin_service import CatalogAdminService
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.seller_service import SellerCatalogService
from app.modules.catalog.service import CatalogService
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.service import PromotionsService
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.service import SellersService
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.service import ShippingService


def build_catalog_service(session: DbSession) -> CatalogService:
    return CatalogService(
        CatalogRepository(session),
        SellersService(SellersRepository(session)),
        PromotionsService(PromotionsRepository(session)),
        ShippingService(ShippingRepository(session)),
    )


def get_seller_catalog(session: DbSession) -> SellerCatalogService:
    return SellerCatalogService(
        CatalogRepository(session),
        build_catalog_service(session),
        SellersService(SellersRepository(session)),
    )


get_catalog_service = build_catalog_service
CatalogSvc = Annotated[CatalogService, Depends(get_catalog_service)]


def get_catalog_admin(session: DbSession) -> CatalogAdminService:
    from app.modules.admin.dependencies import build_admin_service
    from app.modules.sellers.dependencies import build_seller_accounts

    return CatalogAdminService(
        CatalogRepository(session),
        build_catalog_service(session),
        get_seller_catalog(session),
        SellersService(SellersRepository(session)),
        build_seller_accounts(session),
        build_admin_service(session),
    )


CatalogAdmin = Annotated[CatalogAdminService, Depends(get_catalog_admin)]
