"""FastAPI dependencies specific to pharmacy.

Phase: 7
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.pharmacy.repository import PharmacyRepository
from app.modules.pharmacy.service import PharmacyService
from app.modules.users.dependencies import build_users_service


def build_pharmacy_service(session: AsyncSession) -> PharmacyService:
    return PharmacyService(
        PharmacyRepository(session),
        build_users_service(session),
        build_admin_service(session),
    )


def get_pharmacy_service(session: DbSession) -> PharmacyService:
    return build_pharmacy_service(session)


PharmacySvc = Annotated[PharmacyService, Depends(get_pharmacy_service)]
