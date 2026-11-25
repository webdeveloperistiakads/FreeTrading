"""All database queries for catalog.

Phase: 3
"""

from sqlalchemy.ext.asyncio import AsyncSession


class CatalogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
