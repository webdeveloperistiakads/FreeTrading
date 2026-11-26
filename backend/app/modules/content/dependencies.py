"""FastAPI dependencies specific to content.

Phase: 3
"""

from typing import Annotated

from fastapi import Depends

from app.core.database import DbSession
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.content.repository import ContentRepository
from app.modules.content.service import ContentService
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.service import PromotionsService


def get_content_service(session: DbSession) -> ContentService:
    return ContentService(
        ContentRepository(session),
        build_catalog_service(session),
        PromotionsService(PromotionsRepository(session)),
    )


ContentSvc = Annotated[ContentService, Depends(get_content_service)]
