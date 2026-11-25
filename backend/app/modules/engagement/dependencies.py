"""FastAPI dependencies specific to engagement.

Phase: 7
"""

from app.api.deps import DbSession
from app.modules.engagement.repository import EngagementRepository
from app.modules.engagement.service import EngagementService


def get_engagement_service(session: DbSession) -> EngagementService:
    return EngagementService(EngagementRepository(session))
