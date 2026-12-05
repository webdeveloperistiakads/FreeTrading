"""All database queries for search.

Phase: 3
"""

from sqlalchemy.ext.asyncio import AsyncSession


class SearchRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
