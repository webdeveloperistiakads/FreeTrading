"""FastAPI dependencies specific to auth.

Phase: 2
"""

from app.api.deps import DbSession
from app.modules.auth.repository import AuthRepository
from app.modules.auth.service import AuthService


def get_auth_service(session: DbSession) -> AuthService:
    return AuthService(AuthRepository(session))
