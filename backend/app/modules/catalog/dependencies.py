"""FastAPI dependencies specific to catalog.

Phase: 3
"""

from app.api.deps import DbSession
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.service import CatalogService


def get_catalog_service(session: DbSession) -> CatalogService:
    return CatalogService(CatalogRepository(session))
