"""FastAPI dependencies specific to engagement.

Phase: 7
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.engagement.repository import EngagementRepository
from app.modules.engagement.service import EngagementService
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.orders.dependencies import build_orders_service
from app.modules.sellers.dependencies import build_seller_accounts, build_sellers_service
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService


def build_engagement_service(session: AsyncSession) -> EngagementService:
    return EngagementService(
        EngagementRepository(session),
        build_catalog_service(session),
        build_orders_service(session),
        build_sellers_service(session),
        build_seller_accounts(session),
        UsersService(UsersRepository(session), LocationsService(LocationsRepository(session))),
        build_admin_service(session),
    )


def get_engagement_service(session: DbSession) -> EngagementService:
    return build_engagement_service(session)


EngagementSvc = Annotated[EngagementService, Depends(get_engagement_service)]
