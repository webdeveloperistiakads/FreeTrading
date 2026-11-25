"""All database queries for notifications.

Phase: 4
"""

from sqlalchemy.ext.asyncio import AsyncSession


class NotificationsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
