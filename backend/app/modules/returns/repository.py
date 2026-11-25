"""All database queries for returns.

Phase: 7
"""

from sqlalchemy.ext.asyncio import AsyncSession


class ReturnsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
