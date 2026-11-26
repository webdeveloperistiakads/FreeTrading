"""FastAPI dependencies specific to ledger.

Phase: 6
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.ledger.repository import LedgerRepository
from app.modules.ledger.service import LedgerService
from app.modules.orders.dependencies import build_orders_service
from app.modules.sellers.dependencies import (
    build_plans_service,
    build_seller_accounts,
    build_sellers_service,
)
from app.modules.shipping.dependencies import build_shipping_service


def build_ledger_service(session: AsyncSession) -> LedgerService:
    return LedgerService(
        LedgerRepository(session),
        build_orders_service(session),
        build_shipping_service(session),
        build_sellers_service(session),
        build_seller_accounts(session),
        build_plans_service(session),
        build_admin_service(session),
    )


def get_ledger_service(session: DbSession) -> LedgerService:
    return build_ledger_service(session)


LedgerSvc = Annotated[LedgerService, Depends(get_ledger_service)]
