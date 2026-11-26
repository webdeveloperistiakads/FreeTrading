"""FastAPI dependencies specific to promotions.

Phase: 3
"""

from typing import TYPE_CHECKING

from app.core.database import DbSession
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.service import PromotionsService

if TYPE_CHECKING:
    from app.modules.promotions.admin_service import PromotionsAdminService


def get_promotions_service(session: DbSession) -> PromotionsService:
    return PromotionsService(PromotionsRepository(session))


def get_promotions_admin(session: DbSession) -> "PromotionsAdminService":
    from app.modules.admin.dependencies import build_admin_service
    from app.modules.catalog.dependencies import build_catalog_service
    from app.modules.promotions.admin_service import PromotionsAdminService
    from app.modules.sellers.dependencies import build_sellers_service

    return PromotionsAdminService(
        PromotionsRepository(session),
        build_catalog_service(session),
        build_sellers_service(session),
        build_admin_service(session),
    )
