"""All database queries for users.

Phase: 2
"""

from sqlalchemy.ext.asyncio import AsyncSession


class UsersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
