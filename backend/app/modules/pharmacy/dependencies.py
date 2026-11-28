"""FastAPI dependencies specific to pharmacy.

Phase: 7
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.admin.repository import AdminRepository
from app.modules.admin.service import AdminService
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.pharmacy.repository import PharmacyRepository
from app.modules.pharmacy.service import PharmacyService
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService


def build_pharmacy_service(session: AsyncSession) -> PharmacyService:
    return PharmacyService(
        PharmacyRepository(session),
        UsersService(UsersRepository(session), LocationsService(LocationsRepository(session))),
        AdminService(AdminRepository(session)),
    )


def get_pharmacy_service(session: DbSession) -> PharmacyService:
    return build_pharmacy_service(session)


PharmacySvc = Annotated[PharmacyService, Depends(get_pharmacy_service)]
