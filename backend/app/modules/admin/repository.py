"""All database queries for admin.

Phase: 6
"""

from sqlalchemy.ext.asyncio import AsyncSession


class AdminRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
