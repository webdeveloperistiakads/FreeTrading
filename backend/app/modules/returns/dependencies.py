"""FastAPI dependencies specific to returns.

Phase: 7
"""

from app.api.deps import DbSession
from app.modules.returns.repository import ReturnsRepository
from app.modules.returns.service import ReturnsService


def get_returns_service(session: DbSession) -> ReturnsService:
    return ReturnsService(ReturnsRepository(session))
