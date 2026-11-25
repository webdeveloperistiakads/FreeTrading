"""FastAPI dependencies specific to search.

Phase: 3
"""

from app.api.deps import DbSession
from app.modules.search.repository import SearchRepository
from app.modules.search.service import SearchService


def get_search_service(session: DbSession) -> SearchService:
    return SearchService(SearchRepository(session))
