"""FastAPI dependencies specific to users.

Phase: 2
"""

from typing import TYPE_CHECKING, Annotated

from fastapi import Depends

from app.core.database import DbSession
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService

if TYPE_CHECKING:
    from app.modules.users.admin_service import UsersAdminService


def get_users_service(session: DbSession) -> UsersService:
    return UsersService(UsersRepository(session), LocationsService(LocationsRepository(session)))


UsersSvc = Annotated[UsersService, Depends(get_users_service)]


def get_users_admin(session: DbSession) -> "UsersAdminService":
    from app.modules.admin.dependencies import build_admin_service
    from app.modules.auth.dependencies import get_auth_service
    from app.modules.users.admin_service import UsersAdminService

    return UsersAdminService(
        UsersRepository(session), get_auth_service(session), build_admin_service(session)
    )
