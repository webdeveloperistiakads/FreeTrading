"""FastAPI dependencies specific to content.

Phase: 3
"""

from typing import Annotated

from fastapi import Depends

from app.core.database import DbSession
from app.modules.admin.dependencies import build_admin_service
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.content.admin_service import ContentAdminService
from app.modules.content.repository import ContentRepository
from app.modules.content.service import ContentService
from app.modules.promotions.dependencies import build_promotions_service
from app.modules.shipping.dependencies import build_shipping_service


def get_content_service(session: DbSession) -> ContentService:
    return ContentService(
        ContentRepository(session),
        build_catalog_service(session),
        build_promotions_service(session),
        build_shipping_service(session),
    )


ContentSvc = Annotated[ContentService, Depends(get_content_service)]


def get_content_admin(session: DbSession) -> ContentAdminService:
    return ContentAdminService(ContentRepository(session), build_admin_service(session))


ContentAdmin = Annotated[ContentAdminService, Depends(get_content_admin)]
