"""All database queries for shipping.

Phase: 5
"""

from sqlalchemy.ext.asyncio import AsyncSession


class ShippingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
