"""All database queries for checkout.

Phase: 4
"""

from sqlalchemy.ext.asyncio import AsyncSession


class CheckoutRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
