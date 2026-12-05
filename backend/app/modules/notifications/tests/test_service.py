"""Business rule tests for notifications."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.exceptions import NotificationNotFound
from app.modules.notifications.models import Notification
from app.modules.notifications.repository import NotificationsRepository
from app.modules.notifications.service import NotificationsService


def _service(session: AsyncSession) -> NotificationsService:
    return NotificationsService(NotificationsRepository(session))


async def test_queue_then_sent(db_session: AsyncSession) -> None:
    service = _service(db_session)
    row = await service.queue(
        channel="sms", to="+8801712345678", template="otp", payload={"code_sent": True}
    )
    assert (row.status, row.attempts) == ("queued", 0)
    sent = await service.mark_sent(row.id, provider_ref="gw-1")
    assert (sent.status, sent.provider_ref, sent.attempts) == ("sent", "gw-1", 1)
    assert sent.sent_at is not None


async def test_failed_keeps_error_and_counts_attempts(db_session: AsyncSession) -> None:
    service = _service(db_session)
    row = await service.queue(channel="email", to="a@example.com", template="welcome")
    await service.mark_failed(row.id, "gateway timeout")
    failed = await service.mark_failed(row.id, "gateway timeout again")
    assert (failed.status, failed.attempts, failed.error) == ("failed", 2, "gateway timeout again")


async def test_unknown_channel_and_missing_row(db_session: AsyncSession) -> None:
    service = _service(db_session)
    with pytest.raises(ValueError):
        await service.queue(channel="pigeon", to="x", template="t")
    with pytest.raises(NotificationNotFound):
        await service.mark_sent(uuid.uuid4())


async def test_database_refuses_a_bad_status(db_session: AsyncSession) -> None:
    db_session.add(
        Notification(channel="sms", to_address="+8801712345678", template="t", status="lost")
    )
    with pytest.raises(IntegrityError):
        await db_session.flush()
