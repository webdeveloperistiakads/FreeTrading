"""FastAPI dependencies specific to pharmacy.

Phase: 4
"""

from app.modules.pharmacy.service import PharmacyService


def get_pharmacy_service() -> PharmacyService:
    return PharmacyService()
