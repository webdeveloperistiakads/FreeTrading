"""FastAPI dependencies specific to auth.

Phase: 2
"""

from typing import Annotated

from fastapi import Depends

from app.core.database import DbSession
from app.integrations.google import GoogleVerifier, get_google_verifier
from app.modules.auth.repository import AuthRepository
from app.modules.auth.service import AuthService
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService


def get_auth_service(session: DbSession) -> AuthService:
    users = UsersService(UsersRepository(session), LocationsService(LocationsRepository(session)))
    return AuthService(AuthRepository(session), users)


AuthSvc = Annotated[AuthService, Depends(get_auth_service)]
GoogleSvc = Annotated[GoogleVerifier, Depends(get_google_verifier)]
