"""All database queries for webhooks.

Phase: 1
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, AsyncSessionTransaction

from app.modules.webhooks.models import WebhookInbox

ONCE = "uq_webhook_event_keys_provider_event"


class WebhooksRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_if_new(self, **values: Any) -> WebhookInbox | None:
        """Insert the event. Returns None when this provider already sent this event_id."""
        try:
            async with self.session.begin_nested():  # a repeat must not undo the caller's work
                result = await self.session.execute(
                    insert(WebhookInbox).values(**values).returning(WebhookInbox.id)
                )
        except IntegrityError as exc:
            if ONCE not in str(exc.orig):
                raise
            return None
        return await self.session.get(WebhookInbox, result.scalar_one())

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
