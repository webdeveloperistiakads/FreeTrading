"""FastAPI dependencies specific to returns.

Phase: 6
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.orders.dependencies import build_orders_service
from app.modules.returns.repository import ReturnsRepository
from app.modules.returns.service import ReturnsService


def build_returns_service(session: AsyncSession) -> ReturnsService:
    return ReturnsService(
        ReturnsRepository(session),
        build_orders_service(session),
        build_ledger_service(session),
        build_admin_service(session),
    )


def get_returns_service(session: DbSession) -> ReturnsService:
    return build_returns_service(session)


ReturnsSvc = Annotated[ReturnsService, Depends(get_returns_service)]
