"""FastAPI dependencies specific to sellers.

Phase: 5
"""

from app.api.deps import DbSession
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.service import SellersService


def get_sellers_service(session: DbSession) -> SellersService:
    return SellersService(SellersRepository(session))
