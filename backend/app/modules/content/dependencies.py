"""FastAPI dependencies specific to content.

Phase: 3
"""

from app.api.deps import DbSession
from app.modules.content.repository import ContentRepository
from app.modules.content.service import ContentService


def get_content_service(session: DbSession) -> ContentService:
    return ContentService(ContentRepository(session))
