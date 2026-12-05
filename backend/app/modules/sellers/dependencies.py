"""FastAPI dependencies specific to sellers.

Phase: 5

The /seller endpoints use SellerCtx from app/api/deps.py (require_seller_member).
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.notifications.dependencies import build_notifications_service
from app.modules.sellers.admin_service import SellerAdminService
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.service import PlansService, SellerAccountsService, SellersService
from app.modules.users.dependencies import build_users_service


def build_seller_accounts(session: AsyncSession) -> SellerAccountsService:
    return SellerAccountsService(
        SellersRepository(session),
        build_users_service(session),
        build_notifications_service(session),
        build_admin_service(session),
    )


def get_seller_accounts(session: DbSession) -> SellerAccountsService:
    return build_seller_accounts(session)


def build_sellers_service(session: AsyncSession) -> SellersService:
    return SellersService(SellersRepository(session))


def build_plans_service(session: AsyncSession) -> PlansService:
    return PlansService(SellersRepository(session), build_admin_service(session))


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
        build_users_service(session),
        build_admin_service(session),
    )


SellerAdmin = Annotated[SellerAdminService, Depends(get_seller_admin)]
