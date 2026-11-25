"""All database queries for promotions.

Phase: 3
"""

from sqlalchemy.ext.asyncio import AsyncSession


class PromotionsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
