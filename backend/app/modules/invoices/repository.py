"""All database queries for invoices.

Phase: 4
"""

from sqlalchemy.ext.asyncio import AsyncSession


class InvoicesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
