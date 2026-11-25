"""The SMS task, the sessions cleanup job, and "the SMS is queued only after the commit"."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core import events
from app.core.errors import AppError
from app.integrations.sms import get_sms_provider
from app.integrations.sms.base import SmsProvider
from app.integrations.sms.fake import FakeSmsProvider
from app.integrations.sms.gateway_bd import GatewayBdSmsProvider
from app.modules.auth.models import UserSession
from app.modules.auth.service import OTP_EVENT
from app.workers.tasks import sms as sms_tasks
from app.workers.tasks.maintenance import cleanup_sessions
from tests.factories import create_user, last_code

PHONE = "+8801712345678"


def test_sms_task_sends_through_the_provider() -> None:
    sms_tasks.send_sms.apply(args=(PHONE, "Hello")).get()
    assert FakeSmsProvider.outbox[-1] == (PHONE, "Hello")


def test_provider_factory() -> None:
    assert isinstance(get_sms_provider(), FakeSmsProvider)
    assert isinstance(get_sms_provider("gateway_bd"), GatewayBdSmsProvider)


def test_fallback_provider_is_used_when_the_main_one_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Failing(SmsProvider):
        async def send(self, phone: str, text: str) -> None:
            raise RuntimeError("gateway down")

    def pick(name: str | None = None) -> SmsProvider:
        return FakeSmsProvider() if name == "fake" else Failing()

    monkeypatch.setattr(sms_tasks, "get_sms_provider", pick)
    monkeypatch.setattr(
        sms_tasks, "get_settings", lambda: SimpleNamespace(SMS_FALLBACK_PROVIDER="fake")
    )
    asyncio.run(sms_tasks.deliver_sms(PHONE, "via fallback"))
    assert FakeSmsProvider.outbox[-1] == (PHONE, "via fallback")

    monkeypatch.setattr(
        sms_tasks, "get_settings", lambda: SimpleNamespace(SMS_FALLBACK_PROVIDER="")
    )
    with pytest.raises(RuntimeError):
        asyncio.run(sms_tasks.deliver_sms(PHONE, "no fallback"))


async def test_the_sms_is_queued_only_after_the_commit(
    client: httpx.AsyncClient,
    app_db: async_sessionmaker[AsyncSession],
    sms_outbox: list[tuple[str, str]],
) -> None:
    """Uses the real get_db: commit first, then the Celery task is queued."""
    async with app_db() as session:
        await create_user(session, phone=PHONE)
        await session.commit()
    response = await client.post(
        "/api/v1/auth/otp/request", json={"phone": PHONE, "purpose": "login"}
    )
    assert response.status_code == 200
    assert len(sms_outbox) == 1 and last_code(sms_outbox, PHONE)


async def test_a_failed_request_never_sends_the_sms(
    client: httpx.AsyncClient,
    app_db: async_sessionmaker[AsyncSession],
    sms_outbox: list[tuple[str, str]],
) -> None:
    app = client._transport.app  # type: ignore[attr-defined]  # noqa: SLF001
    from app.api.deps import DbSession

    @app.post("/api/v1/_probe/fail-after-publish")
    async def fail(session: DbSession) -> None:
        await events.publish(OTP_EVENT, {"phone": PHONE, "code": "123456", "purpose": "login"})
        raise AppError("boom", "Something broke after the code was made.", 400)

    response = await client.post("/api/v1/_probe/fail-after-publish")
    assert response.status_code == 400
    assert sms_outbox == []


async def test_cleanup_sessions_task_deletes_old_rows(
    db_engine: AsyncEngine,
    app_db: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.workers.tasks.maintenance.get_settings",
        lambda: SimpleNamespace(DATABASE_URL=db_engine.url.render_as_string(hide_password=False)),
    )
    async with app_db() as session:
        user = await create_user(session)
        now = datetime.now(UTC)
        for i, (expires, revoked) in enumerate(
            [
                (now + timedelta(days=5), None),
                (now - timedelta(days=40), None),
                (now, now - timedelta(days=9)),
            ]
        ):
            session.add(
                UserSession(
                    user_id=user.id,
                    refresh_token_hash=f"hash-{i}".ljust(64, "x"),
                    last_used_at=now,
                    expires_at=expires,
                    revoked_at=revoked,
                )
            )
        await session.commit()

    deleted = await asyncio.to_thread(lambda: cleanup_sessions.apply().get())
    assert deleted == 2
    async with app_db() as session:
        left = (
            await session.execute(select(text("count(*)")).select_from(UserSession))
        ).scalar_one()
    assert left == 1
