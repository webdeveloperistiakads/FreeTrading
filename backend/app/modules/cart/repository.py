"""All database queries for cart.

Phase: 4
"""

from sqlalchemy.ext.asyncio import AsyncSession


class CartRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
