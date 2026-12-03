"""FastAPI dependencies specific to auth.

Phase: 2
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.integrations.google import GoogleVerifier, get_google_verifier
from app.modules.admin.dependencies import build_staff_service
from app.modules.auth.repository import AuthRepository
from app.modules.auth.service import AuthService
from app.modules.users.dependencies import build_users_service


def build_auth_service(session: AsyncSession) -> AuthService:
    return AuthService(
        AuthRepository(session), build_users_service(session), build_staff_service(session)
    )


def get_auth_service(session: DbSession) -> AuthService:
    return build_auth_service(session)


AuthSvc = Annotated[AuthService, Depends(get_auth_service)]
GoogleSvc = Annotated[GoogleVerifier, Depends(get_google_verifier)]
