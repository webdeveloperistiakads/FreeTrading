"""All database queries for notifications.

Phase: 1
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.models import Notification, SmsMessage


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

    # ------------------------------------------------------------------ the SMS log
    async def sms(self, message_id: uuid.UUID) -> SmsMessage | None:
        return await self.session.get(SmsMessage, message_id)

    async def add_sms(self, row: SmsMessage) -> SmsMessage:
        self.session.add(row)
        await self.session.flush()
        return row

    async def sms_list(
        self, status: str | None, before: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[SmsMessage]:
        query = select(SmsMessage)
        if status:
            query = query.where(SmsMessage.status == status)
        if before:
            query = query.where(tuple_(SmsMessage.created_at, SmsMessage.id) < before)
        query = query.order_by(SmsMessage.created_at.desc(), SmsMessage.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def sms_counts_since(self, since: datetime) -> dict[str, int]:
        """{status: how many} for texts created since then."""
        result = await self.session.execute(
            select(SmsMessage.status, func.count())
            .where(SmsMessage.created_at >= since)
            .group_by(SmsMessage.status)
        )
        return {status: count for status, count in result.all()}
