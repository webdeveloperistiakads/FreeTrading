"""All database queries for content.

Phase: 3
"""

from sqlalchemy.ext.asyncio import AsyncSession


class ContentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
