"""All database queries for engagement.

Phase: 7
"""

from sqlalchemy.ext.asyncio import AsyncSession


class EngagementRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
