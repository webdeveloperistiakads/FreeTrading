"""FastAPI dependencies specific to users.

Phase: 2
"""

from typing import Annotated

from fastapi import Depends

from app.core.database import DbSession
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService


def get_users_service(session: DbSession) -> UsersService:
    return UsersService(UsersRepository(session), LocationsService(LocationsRepository(session)))


UsersSvc = Annotated[UsersService, Depends(get_users_service)]
