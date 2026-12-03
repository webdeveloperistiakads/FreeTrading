"""FastAPI dependencies specific to admin.

Phase: 6
"""

from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession, ReadDbSession
from app.core.db_limits import long_job
from app.modules.admin.repository import AdminRepository
from app.modules.admin.service import AdminService
from app.modules.admin.staff_repository import StaffRepository
from app.modules.admin.staff_service import StaffService

if TYPE_CHECKING:
    from app.modules.admin.reports_service import ReportsService


def build_admin_service(session: AsyncSession) -> AdminService:
    return AdminService(AdminRepository(session))


def get_admin_service(session: DbSession) -> AdminService:
    return build_admin_service(session)


def get_audit_reader(session: ReadDbSession) -> AdminService:
    """For the audit log page, which only reads: it may be a few seconds behind."""
    return build_admin_service(session)


def build_staff_service(session: AsyncSession) -> StaffService:
    return StaffService(StaffRepository(session), build_admin_service(session))


def get_staff_service(session: DbSession) -> StaffService:
    return build_staff_service(session)


async def get_reports_service(session: ReadDbSession) -> "ReportsService":
    """Reports only read, from the replica when there is one. They may take longer than a page."""
    from app.modules.admin.reports_service import ReportsService
    from app.modules.catalog.dependencies import build_catalog_service
    from app.modules.ledger.dependencies import build_ledger_service
    from app.modules.orders.dependencies import build_orders_service
    from app.modules.sellers.dependencies import build_sellers_service

    await long_job(session, "reports.export")
    return ReportsService(
        build_orders_service(session),
        build_catalog_service(session),
        build_sellers_service(session),
        build_ledger_service(session),
    )
