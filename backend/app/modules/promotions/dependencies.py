"""FastAPI dependencies specific to promotions.

Phase: 3
"""

from app.api.deps import DbSession
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.service import PromotionsService


def get_promotions_service(session: DbSession) -> PromotionsService:
    return PromotionsService(PromotionsRepository(session))
