"""FastAPI dependencies specific to orders.

Phase: 4
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession
from app.modules.admin.repository import AdminRepository
from app.modules.admin.service import AdminService
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.invoices.dependencies import build_invoices_service
from app.modules.orders.repository import OrdersRepository
from app.modules.orders.service import OrdersService
from app.modules.payments.repository import PaymentsRepository
from app.modules.payments.service import PaymentsService
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.service import PromotionsService
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.service import SellersService


def build_orders_service(session: AsyncSession) -> OrdersService:
    return OrdersService(
        OrdersRepository(session),
        build_catalog_service(session),
        PromotionsService(PromotionsRepository(session)),
        PaymentsService(PaymentsRepository(session)),
        SellersService(SellersRepository(session)),
        build_invoices_service(session),
        AdminService(AdminRepository(session)),
    )


def get_orders_service(session: DbSession) -> OrdersService:
    return build_orders_service(session)


OrdersSvc = Annotated[OrdersService, Depends(get_orders_service)]
