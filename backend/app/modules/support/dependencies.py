"""FastAPI dependencies specific to support.

Phase: 7
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.support.repository import SupportRepository
from app.modules.support.service import SupportService
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService


def build_support_service(session: AsyncSession) -> SupportService:
    return SupportService(
        SupportRepository(session),
        UsersService(UsersRepository(session), LocationsService(LocationsRepository(session))),
        build_admin_service(session),
    )


def get_support_service(session: DbSession) -> SupportService:
    return build_support_service(session)


SupportSvc = Annotated[SupportService, Depends(get_support_service)]
