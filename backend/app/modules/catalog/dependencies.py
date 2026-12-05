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
from app.modules.promotions.dependencies import build_promotions_service
from app.modules.sellers.dependencies import build_sellers_service
from app.modules.shipping.dependencies import build_shipping_service


def build_catalog_service(session: DbSession) -> CatalogService:
    return CatalogService(
        CatalogRepository(session),
        build_sellers_service(session),
        build_promotions_service(session),
        build_shipping_service(session),
    )


def get_seller_catalog(session: DbSession) -> SellerCatalogService:
    return SellerCatalogService(
        CatalogRepository(session),
        build_catalog_service(session),
        build_sellers_service(session),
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
        build_sellers_service(session),
        build_seller_accounts(session),
        build_admin_service(session),
    )


CatalogAdmin = Annotated[CatalogAdminService, Depends(get_catalog_admin)]
