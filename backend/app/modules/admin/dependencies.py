"""FastAPI dependencies specific to admin.

Phase: 6
"""

from app.api.deps import DbSession
from app.modules.admin.repository import AdminRepository
from app.modules.admin.service import AdminService


def get_admin_service(session: DbSession) -> AdminService:
    return AdminService(AdminRepository(session))
