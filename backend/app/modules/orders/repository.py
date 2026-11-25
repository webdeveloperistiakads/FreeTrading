"""All database queries for orders.

Phase: 4
"""

from sqlalchemy.ext.asyncio import AsyncSession


class OrdersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
