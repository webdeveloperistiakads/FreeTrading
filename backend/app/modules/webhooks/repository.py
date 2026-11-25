"""All database queries for webhooks.

Phase: 5
"""

from sqlalchemy.ext.asyncio import AsyncSession


class WebhooksRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
