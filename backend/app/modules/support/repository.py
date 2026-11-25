"""All database queries for support.

Phase: 7
"""

from sqlalchemy.ext.asyncio import AsyncSession


class SupportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
