"""FastAPI dependencies specific to locations.

Phase: 1
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService


def build_locations_service(session: AsyncSession) -> LocationsService:
    return LocationsService(LocationsRepository(session))


def get_locations_service(session: DbSession) -> LocationsService:
    return build_locations_service(session)
