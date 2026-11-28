"""FastAPI dependencies specific to support.

Phase: 7
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.support.repository import SupportRepository
from app.modules.support.service import SupportService
from app.modules.users.dependencies import build_users_service


def build_support_service(session: AsyncSession) -> SupportService:
    return SupportService(
        SupportRepository(session),
        build_users_service(session),
        build_admin_service(session),
    )


def get_support_service(session: DbSession) -> SupportService:
    return build_support_service(session)


SupportSvc = Annotated[SupportService, Depends(get_support_service)]
