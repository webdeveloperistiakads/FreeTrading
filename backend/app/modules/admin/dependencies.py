"""FastAPI dependencies specific to admin.

Phase: 6
"""

from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession, ReadDbSession
from app.modules.admin.repository import AdminRepository
from app.modules.admin.service import AdminService

if TYPE_CHECKING:
    from app.modules.admin.reports_service import ReportsService


def build_admin_service(session: AsyncSession) -> AdminService:
    return AdminService(AdminRepository(session))


def get_admin_service(session: DbSession) -> AdminService:
    return build_admin_service(session)


def get_reports_service(session: ReadDbSession) -> "ReportsService":
    """Reports only read, from the replica when there is one."""
    from app.modules.admin.reports_service import ReportsService
    from app.modules.catalog.dependencies import build_catalog_service
    from app.modules.ledger.dependencies import build_ledger_service
    from app.modules.orders.dependencies import build_orders_service
    from app.modules.sellers.dependencies import build_sellers_service

    return ReportsService(
        build_orders_service(session),
        build_catalog_service(session),
        build_sellers_service(session),
        build_ledger_service(session),
    )
