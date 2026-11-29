"""Business rules for notifications; the only place other modules may call.

Phase: 1
"""

import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.pagination import CursorPage, decode_cursor, encode_cursor
from app.core.phone import mask_phone
from app.modules.notifications.exceptions import NotificationNotFound
from app.modules.notifications.models import CHANNELS, Notification, SmsMessage
from app.modules.notifications.repository import NotificationsRepository
from app.modules.notifications.schemas import SmsMessageOut, SmsStatus, SmsSummary

SMS_ALERT_MINUTES = 15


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

    # ------------------------------------------------------------------ the SMS log
    async def sms_started(
        self, message_id: uuid.UUID, *, phone: str, template: str, parts: int, provider: str
    ) -> bool:
        """Note that a text is about to be sent. False when it already was sent: a task that
        runs twice must not text a person twice."""
        row = await self.repo.sms(message_id)
        if row is None:
            await self.repo.add_sms(
                SmsMessage(
                    id=message_id,
                    to_phone=phone,
                    template=template[:80],
                    parts=parts,
                    provider=provider,
                    status="queued",
                    attempts=0,
                )
            )
            return True
        return row.status != "sent"

    async def sms_attempted(
        self,
        message_id: uuid.UUID,
        *,
        status: SmsStatus,
        provider: str,
        error: str | None = None,
        provider_message_id: str | None = None,
    ) -> None:
        """The result of one try. status "queued" means it will be tried again."""
        row = await self.repo.sms(message_id)
        if row is None:
            return
        row.status, row.provider, row.error = status, provider, error[:500] if error else None
        row.attempts += 1
        if status == "sent":
            row.provider_message_id = provider_message_id
            row.sent_at = datetime.now(UTC)

    async def sms_page(
        self, status: SmsStatus | None, cursor: str | None, limit: int
    ) -> CursorPage[SmsMessageOut]:
        before = None
        if cursor:
            last_id, created = decode_cursor(cursor)
            before = (created, uuid.UUID(last_id))
        rows = await self.repo.sms_list(status, before, limit + 1)
        more = len(rows) > limit
        rows = rows[:limit]
        return CursorPage(
            items=[
                SmsMessageOut(
                    id=row.id,
                    to_phone=mask_phone(row.to_phone),
                    template=row.template,
                    parts=row.parts,
                    provider=row.provider,
                    status=row.status,
                    provider_message_id=row.provider_message_id,
                    error=row.error,
                    attempts=row.attempts,
                    created_at=row.created_at,
                    sent_at=row.sent_at,
                )
                for row in rows
            ],
            next_cursor=encode_cursor(str(rows[-1].id), rows[-1].created_at) if more else None,
        )

    async def sms_summary(self, now: datetime | None = None) -> SmsSummary:
        """The last 15 minutes: more than 5 percent failed is an alert (docs/monitoring.md)."""
        since = (now or datetime.now(UTC)) - timedelta(minutes=SMS_ALERT_MINUTES)
        counts = await self.repo.sms_counts_since(since)
        total, failed = sum(counts.values()), counts.get("failed", 0)
        return SmsSummary(
            window_minutes=SMS_ALERT_MINUTES,
            total=total,
            failed=failed,
            failed_percent=round(failed * 100 / total, 1) if total else 0.0,
            alert=failed * 100 > total * 5,
        )

    # ------------------------------------------------------------------ tasks to queue later
    async def keep_task(self, name: str, args: list[Any]) -> None:
        await self.repo.add_deferred(name, args)

    async def redeliver_one(self, send: Callable[[str, list[Any], str], Awaitable[None]]) -> bool:
        """Queue the oldest kept task. False when there is none. When `send` raises, the row
        stays (the caller's transaction is rolled back)."""
        row = await self.repo.oldest_deferred()
        if row is None:
            return False
        await send(row.name, row.args, row.id.hex)
        await self.repo.remove_deferred(row)
        return True
