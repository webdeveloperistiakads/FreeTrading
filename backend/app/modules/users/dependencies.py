"""FastAPI dependencies specific to users.

Phase: 2
"""

from typing import TYPE_CHECKING, Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.locations.dependencies import build_locations_service
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService

if TYPE_CHECKING:
    from app.modules.users.admin_service import UsersAdminService


def build_users_service(session: AsyncSession) -> UsersService:
    return UsersService(UsersRepository(session), build_locations_service(session))


def get_users_service(session: DbSession) -> UsersService:
    return build_users_service(session)


UsersSvc = Annotated[UsersService, Depends(get_users_service)]


def get_users_admin(session: DbSession) -> "UsersAdminService":
    from app.modules.admin.dependencies import build_admin_service, build_staff_service
    from app.modules.auth.dependencies import get_auth_service
    from app.modules.users.admin_service import UsersAdminService

    return UsersAdminService(
        UsersRepository(session),
        get_auth_service(session),
        build_admin_service(session),
        build_staff_service(session),
    )
