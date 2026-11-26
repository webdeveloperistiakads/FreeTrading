"""FastAPI dependencies specific to sellers.

Phase: 5

The /seller endpoints use SellerCtx from app/api/deps.py (require_seller_member).
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.repository import AdminRepository
from app.modules.admin.service import AdminService
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.notifications.repository import NotificationsRepository
from app.modules.notifications.service import NotificationsService
from app.modules.sellers.admin_service import SellerAdminService
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.service import PlansService, SellerAccountsService, SellersService
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService


def build_seller_accounts(session: AsyncSession) -> SellerAccountsService:
    return SellerAccountsService(
        SellersRepository(session),
        UsersService(UsersRepository(session), LocationsService(LocationsRepository(session))),
        NotificationsService(NotificationsRepository(session)),
        AdminService(AdminRepository(session)),
    )


def get_seller_accounts(session: DbSession) -> SellerAccountsService:
    return build_seller_accounts(session)


def build_sellers_service(session: AsyncSession) -> SellersService:
    return SellersService(SellersRepository(session))


def build_plans_service(session: AsyncSession) -> PlansService:
    return PlansService(SellersRepository(session), AdminService(AdminRepository(session)))


def get_plans_service(session: DbSession) -> PlansService:
    return build_plans_service(session)


def get_sellers_service(session: DbSession) -> SellersService:
    return build_sellers_service(session)


SellersSvc = Annotated[SellersService, Depends(get_sellers_service)]
PlansSvc = Annotated[PlansService, Depends(get_plans_service)]
SellerAccounts = Annotated[SellerAccountsService, Depends(get_seller_accounts)]


def get_seller_admin(session: DbSession) -> SellerAdminService:
    return SellerAdminService(
        SellersRepository(session),
        build_seller_accounts(session),
        UsersService(UsersRepository(session), LocationsService(LocationsRepository(session))),
        AdminService(AdminRepository(session)),
    )


SellerAdmin = Annotated[SellerAdminService, Depends(get_seller_admin)]
