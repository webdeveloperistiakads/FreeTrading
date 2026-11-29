"""Building the online payments service (kept apart: it needs the orders module, which needs the
payment records of dependencies.py).

Phase: 10
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.orders.dependencies import build_orders_service
from app.modules.payments.dependencies import build_payments_service
from app.modules.payments.online_service import OnlinePaymentsService
from app.modules.sellers.dependencies import build_seller_accounts


def build_online_payments(session: AsyncSession) -> OnlinePaymentsService:
    return OnlinePaymentsService(
        build_payments_service(session),
        build_orders_service(session),
        build_seller_accounts(session),
        build_admin_service(session),
    )


def get_online_payments(session: DbSession) -> OnlinePaymentsService:
    return build_online_payments(session)


OnlinePayments = Annotated[OnlinePaymentsService, Depends(get_online_payments)]
