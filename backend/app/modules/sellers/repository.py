"""All database queries for sellers.

Phase: 5
"""

from sqlalchemy.ext.asyncio import AsyncSession


class SellersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
