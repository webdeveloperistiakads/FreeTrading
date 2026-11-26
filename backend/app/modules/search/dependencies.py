"""FastAPI dependencies specific to search.

Phase: 3
"""

from typing import Annotated

from fastapi import Depends

from app.core.database import DbSession
from app.integrations.search import get_search_index
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.search.service import SearchService


def get_search_service(session: DbSession) -> SearchService:
    return SearchService(get_search_index(), build_catalog_service(session))


SearchSvc = Annotated[SearchService, Depends(get_search_service)]
