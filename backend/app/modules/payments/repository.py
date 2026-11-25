"""All database queries for payments.

Phase: 4
"""

from sqlalchemy.ext.asyncio import AsyncSession


class PaymentsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
