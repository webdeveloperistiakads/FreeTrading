"""FastAPI dependencies specific to returns.

Phase: 6
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.orders.dependencies import build_orders_service
from app.modules.payments.dependencies import build_payments_service
from app.modules.returns.repository import ReturnsRepository
from app.modules.returns.requests_service import ReturnRequestsService
from app.modules.returns.service import ReturnsService
from app.modules.sellers.dependencies import build_seller_accounts, build_sellers_service
from app.modules.shipping.dependencies import build_shipping_service


def build_returns_service(session: AsyncSession) -> ReturnsService:
    return ReturnsService(
        ReturnsRepository(session),
        build_orders_service(session),
        build_ledger_service(session),
        build_admin_service(session),
        build_payments_service(session),
    )


def get_returns_service(session: DbSession) -> ReturnsService:
    return build_returns_service(session)


ReturnsSvc = Annotated[ReturnsService, Depends(get_returns_service)]


def build_return_requests(session: AsyncSession) -> ReturnRequestsService:
    return ReturnRequestsService(
        ReturnsRepository(session),
        build_returns_service(session),
        build_orders_service(session),
        build_catalog_service(session),
        build_sellers_service(session),
        build_seller_accounts(session),
        build_shipping_service(session),
        build_admin_service(session),
    )


def get_return_requests(session: DbSession) -> ReturnRequestsService:
    return build_return_requests(session)


ReturnRequests = Annotated[ReturnRequestsService, Depends(get_return_requests)]
