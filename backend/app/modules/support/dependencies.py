"""FastAPI dependencies specific to support.

Phase: 7
"""

from app.api.deps import DbSession
from app.modules.support.repository import SupportRepository
from app.modules.support.service import SupportService


def get_support_service(session: DbSession) -> SupportService:
    return SupportService(SupportRepository(session))
