"""All database queries for webhooks.

Phase: 1
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, AsyncSessionTransaction

from app.modules.webhooks.models import WebhookInbox


class WebhooksRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_if_new(self, **values: Any) -> WebhookInbox | None:
        """Insert the event. Returns None when this provider already sent this event_id."""
        result = await self.session.execute(
            insert(WebhookInbox)
            .values(**values)
            .on_conflict_do_nothing(constraint="uq_webhooks_inbox_provider_event")
            .returning(WebhookInbox.id)
        )
        new_id = result.scalar_one_or_none()
        return None if new_id is None else await self.session.get(WebhookInbox, new_id)

    async def get(self, inbox_id: uuid.UUID) -> WebhookInbox | None:
        return await self.session.get(WebhookInbox, inbox_id)

    async def list_pending(self, limit: int = 100) -> list[WebhookInbox]:
        query = (
            select(WebhookInbox)
            .where(WebhookInbox.status == "received", WebhookInbox.signature_ok.is_(True))
            .order_by(WebhookInbox.created_at)
            .limit(limit)
        )
        return list((await self.session.execute(query)).scalars())

    async def lock(self, inbox_id: uuid.UUID) -> WebhookInbox | None:
        """Two copies of the processing task take turns on this row."""
        return (
            await self.session.execute(
                select(WebhookInbox)
                .where(WebhookInbox.id == inbox_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()

    def savepoint(self) -> AsyncSessionTransaction:
        return self.session.begin_nested()
