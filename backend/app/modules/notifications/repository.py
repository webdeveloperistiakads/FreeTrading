"""All database queries for notifications.

Phase: 1
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.models import Notification


class NotificationsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, **values: Any) -> Notification:
        row = Notification(**values)
        self.session.add(row)
        await self.session.flush()
        return row

    async def get(self, notification_id: uuid.UUID) -> Notification | None:
        return await self.session.get(Notification, notification_id)

    async def for_seller(self, seller_id: uuid.UUID, limit: int) -> list[Notification]:
        result = await self.session.execute(
            select(Notification)
            .where(Notification.seller_id == seller_id, Notification.channel == "in_app")
            .order_by(Notification.created_at.desc(), Notification.id)
            .limit(limit)
        )
        return list(result.scalars())
