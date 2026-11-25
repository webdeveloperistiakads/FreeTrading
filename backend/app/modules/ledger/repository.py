"""All database queries for ledger.

Phase: 6
"""

from sqlalchemy.ext.asyncio import AsyncSession


class LedgerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
