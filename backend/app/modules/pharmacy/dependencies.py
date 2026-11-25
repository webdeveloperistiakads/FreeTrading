"""FastAPI dependencies specific to pharmacy.

Phase: 7
"""

from app.api.deps import DbSession
from app.modules.pharmacy.repository import PharmacyRepository
from app.modules.pharmacy.service import PharmacyService


def get_pharmacy_service(session: DbSession) -> PharmacyService:
    return PharmacyService(PharmacyRepository(session))
