"""All database queries for pharmacy.

Phase: 7
"""

from sqlalchemy.ext.asyncio import AsyncSession


class PharmacyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
