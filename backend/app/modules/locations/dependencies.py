"""FastAPI dependencies specific to locations.

Phase: 1
"""

from app.api.deps import DbSession
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService


def get_locations_service(session: DbSession) -> LocationsService:
    return LocationsService(LocationsRepository(session))
