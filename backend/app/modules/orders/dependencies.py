"""FastAPI dependencies specific to orders.

Phase: 4
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.invoices.dependencies import build_invoices_service
from app.modules.orders.repository import OrdersRepository
from app.modules.orders.service import OrdersService
from app.modules.payments.dependencies import build_payments_service
from app.modules.promotions.dependencies import build_promotions_service
from app.modules.sellers.dependencies import build_sellers_service


def build_orders_service(session: AsyncSession) -> OrdersService:
    return OrdersService(
        OrdersRepository(session),
        build_catalog_service(session),
        build_promotions_service(session),
        build_payments_service(session),
        build_sellers_service(session),
        build_invoices_service(session),
        build_admin_service(session),
    )


def get_orders_service(session: DbSession) -> OrdersService:
    return build_orders_service(session)


OrdersSvc = Annotated[OrdersService, Depends(get_orders_service)]
