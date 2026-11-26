"""Business rules for notifications; the only place other modules may call.

Phase: 1
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.modules.notifications.exceptions import NotificationNotFound
from app.modules.notifications.models import CHANNELS, Notification
from app.modules.notifications.repository import NotificationsRepository


class NotificationsService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: NotificationsRepository) -> None:
        self.repo = repo

    async def queue(
        self,
        *,
        channel: str,
        to: str,
        template: str,
        payload: dict[str, Any] | None = None,
        user_id: uuid.UUID | None = None,
    ) -> Notification:
        """Create the log row (status queued). The caller then queues the Celery task
        after the commit (publish an event; see core/events.py)."""
        if channel not in CHANNELS:
            raise ValueError(f"unknown channel: {channel}")
        return await self.repo.add(
            channel=channel,
            to_address=to,
            template=template,
            payload=payload or {},
            user_id=user_id,
        )

    async def record_in_app(
        self,
        *,
        template: str,
        text: str,
        user_id: uuid.UUID | None = None,
        seller_id: uuid.UUID | None = None,
        payload: dict[str, Any] | None = None,
    ) -> Notification:
        """A message shown inside the site. It is delivered as soon as it is saved."""
        return await self.repo.add(
            channel="in_app",
            to_address=f"seller:{seller_id}" if seller_id else f"user:{user_id}",
            template=template,
            payload={**(payload or {}), "text": text},
            user_id=user_id,
            seller_id=seller_id,
            status="sent",
            sent_at=datetime.now(UTC),
        )

    async def for_seller(self, seller_id: uuid.UUID, limit: int) -> list[Notification]:
        return await self.repo.for_seller(seller_id, limit)

    async def _get(self, notification_id: uuid.UUID) -> Notification:
        row = await self.repo.get(notification_id)
        if row is None:
            raise NotificationNotFound(notification_id)
        return row

    async def mark_sent(
        self, notification_id: uuid.UUID, provider_ref: str | None = None
    ) -> Notification:
        row = await self._get(notification_id)
        row.status, row.provider_ref, row.error = "sent", provider_ref, None
        row.attempts += 1
        row.sent_at = datetime.now(UTC)
        return row

    async def mark_failed(self, notification_id: uuid.UUID, error: str) -> Notification:
        row = await self._get(notification_id)
        row.status, row.error = "failed", error[:2000]
        row.attempts += 1
        return row
