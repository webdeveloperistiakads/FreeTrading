"""Sending one text: retries, the fallback, the SMS log, what is written to the logs, and the
check script. Gateways are fake HTTP servers."""

import asyncio
import io
import logging
import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from celery.exceptions import Retry
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.integrations.sms.base import SmsError, SmsNetworkError, SmsProvider
from app.integrations.sms.http import HttpSmsProvider
from app.modules.notifications.dependencies import build_notifications_service
from app.modules.notifications.models import SmsMessage
from app.workers.tasks import sms as sms_tasks
from scripts import sms_check
from tests.test_sms_http import GOOD, KEY, PHONE, Gateway

SECOND_KEY = "second-gateway-key-71bd"
TEXT = "Your Freya code is 482913. It expires in 5 minutes."


class Net:
    """Two fake gateways behind the provider names "http" and "http_fallback"."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, fallback: bool = True) -> None:
        self.main, self.second = Gateway(), Gateway()
        values: dict[str, Any] = dict(GOOD)
        if fallback:
            values |= {
                "SMS_FALLBACK_PROVIDER": "http_fallback",
                "SMS_FALLBACK_HTTP_URL": "https://second.test/send",
                "SMS_FALLBACK_API_KEY": SECOND_KEY,
                "SMS_FALLBACK_SUCCESS_MATCH": "status=SUCCESS",
            }
        self.settings = Settings(_env_file=None, **values)  # type: ignore[call-arg]
        monkeypatch.setattr(sms_tasks, "get_settings", lambda: self.settings)
        monkeypatch.setattr(sms_tasks, "get_sms_provider", self.provider)

    def provider(self, name: str) -> SmsProvider:
        gateway = self.second if name == "http_fallback" else self.main
        config = self.settings.sms_http(fallback=name == "http_fallback")
        return HttpSmsProvider(config, transport=httpx.MockTransport(gateway))


@pytest.fixture
def written() -> Iterator[io.StringIO]:
    """Everything the app logs, exactly as the real formatter writes it."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    before = root.level
    root.addHandler(handler)
    root.setLevel(logging.DEBUG)
    yield stream
    root.removeHandler(handler)
    root.setLevel(before)


async def row(maker: async_sessionmaker[AsyncSession], message_id: uuid.UUID) -> SmsMessage:
    async with maker() as session:
        found = await session.get(SmsMessage, message_id)
    assert found is not None
    return found


async def send(message_id: uuid.UUID, last_try: bool = True) -> None:
    await sms_tasks.deliver_sms(PHONE, TEXT, "otp_login", message_id, last_try=last_try)


async def test_success_is_logged_once_and_never_sent_twice(
    monkeypatch: pytest.MonkeyPatch,
    app_db: async_sessionmaker[AsyncSession],
    written: io.StringIO,
) -> None:
    net, message_id = Net(monkeypatch), uuid.uuid4()
    await send(message_id)
    await send(message_id)  # the same task running again
    assert len(net.main.requests) == 1 and net.second.requests == []
    saved = await row(app_db, message_id)
    assert (saved.status, saved.template, saved.parts, saved.provider, saved.attempts) == (
        "sent",
        "otp_login",
        1,
        "http",
        1,
    )
    assert saved.to_phone == PHONE and saved.sent_at is not None and saved.error is None
    log = written.getvalue()
    assert "sms sent" in log and "+88017•••••678" in log
    for private in (KEY, "1712345678", "482913"):
        assert private not in log


async def test_a_refused_text_fails_with_the_reason_and_no_key(
    monkeypatch: pytest.MonkeyPatch,
    app_db: async_sessionmaker[AsyncSession],
    written: io.StringIO,
) -> None:
    net, message_id = Net(monkeypatch, fallback=False), uuid.uuid4()
    net.main.body = {"status": "FAILED", "error": f"unknown api key {KEY}"}
    with pytest.raises(SmsError):
        await send(message_id, last_try=False)
    saved = await row(app_db, message_id)
    assert saved.status == "failed" and saved.attempts == 1
    assert saved.error and "unknown api key ***" in saved.error and KEY not in saved.error
    assert "sms failed" in written.getvalue() and KEY not in written.getvalue()


async def test_a_timeout_after_sending_fails_without_another_try(
    monkeypatch: pytest.MonkeyPatch, app_db: async_sessionmaker[AsyncSession]
) -> None:
    net, message_id = Net(monkeypatch), uuid.uuid4()
    net.main.error = httpx.ReadTimeout
    for _ in range(2):
        await sms_tasks.get_redis().set("sms:failures:http", 0)
    with pytest.raises(SmsError) as caught:
        await send(message_id, last_try=False)
    assert not isinstance(caught.value, SmsNetworkError)
    saved = await row(app_db, message_id)
    assert saved.status == "failed" and saved.error and "may have gone out" in saved.error


async def test_retry_then_success(
    monkeypatch: pytest.MonkeyPatch, app_db: async_sessionmaker[AsyncSession]
) -> None:
    net, message_id = Net(monkeypatch), uuid.uuid4()
    net.main.error = httpx.ConnectError
    with pytest.raises(SmsNetworkError):
        await send(message_id, last_try=False)
    waiting = await row(app_db, message_id)
    assert waiting.status == "queued" and waiting.error and "ConnectError" in waiting.error
    net.main.error = None
    await send(message_id, last_try=False)
    saved = await row(app_db, message_id)
    assert (saved.status, saved.attempts, saved.error) == ("sent", 2, None)
    assert len(net.main.requests) == 2 and net.second.requests == []
    # the success cleared the count of failures in a row
    assert await sms_tasks.get_redis().get("sms:failures:http") is None


async def test_the_fallback_takes_over_after_three_failures_in_a_row(
    monkeypatch: pytest.MonkeyPatch,
    app_db: async_sessionmaker[AsyncSession],
    written: io.StringIO,
) -> None:
    net, message_id = Net(monkeypatch), uuid.uuid4()
    net.main.error = httpx.ConnectError
    for _ in range(2):
        with pytest.raises(SmsNetworkError):
            await send(message_id, last_try=False)
    assert net.second.requests == []
    await send(message_id, last_try=False)  # the third failure: the fallback sends this one
    saved = await row(app_db, message_id)
    assert (saved.status, saved.provider, saved.attempts) == ("sent", "http_fallback", 4)
    assert len(net.main.requests) == 3 and len(net.second.requests) == 1
    # the next text goes straight to the fallback
    await send(uuid.uuid4())
    assert len(net.main.requests) == 3 and len(net.second.requests) == 2
    log = written.getvalue()
    assert "switching to the fallback sms provider" in log
    for private in (KEY, SECOND_KEY, "1712345678", "482913"):
        assert private not in log
    # left alone for 10 minutes, the main gateway is tried again
    assert 0 < await sms_tasks.get_redis().ttl("sms:failures:http") <= 600
    await sms_tasks.get_redis().delete("sms:failures:http")
    net.main.error = None
    await send(uuid.uuid4())
    assert len(net.main.requests) == 4


async def test_a_text_that_may_have_gone_out_is_not_repeated_by_the_fallback(
    monkeypatch: pytest.MonkeyPatch, app_db: async_sessionmaker[AsyncSession]
) -> None:
    net = Net(monkeypatch)
    net.main.error = httpx.ReadTimeout
    await sms_tasks.get_redis().set("sms:failures:http", 2)
    with pytest.raises(SmsError):
        await send(uuid.uuid4())
    assert net.second.requests == []
    await send(uuid.uuid4())  # but the next text uses it
    assert len(net.second.requests) == 1


async def test_both_gateways_down(
    monkeypatch: pytest.MonkeyPatch, app_db: async_sessionmaker[AsyncSession]
) -> None:
    net, message_id = Net(monkeypatch), uuid.uuid4()
    net.main.error = net.second.error = httpx.ConnectError
    await sms_tasks.get_redis().set("sms:failures:http", 2)
    with pytest.raises(SmsNetworkError):
        await send(message_id)
    saved = await row(app_db, message_id)
    assert (saved.status, saved.provider) == ("failed", "http_fallback")


async def test_an_unexpected_error_is_not_retried_or_repeated(
    monkeypatch: pytest.MonkeyPatch,
    app_db: async_sessionmaker[AsyncSession],
    written: io.StringIO,
) -> None:
    class Broken(SmsProvider):
        async def send(self, phone: str, text: str, reference: str = "") -> str | None:
            raise RuntimeError(f"boom {phone} {text}")

    message_id = uuid.uuid4()
    monkeypatch.setattr(sms_tasks, "get_sms_provider", lambda name: Broken())
    with pytest.raises(SmsError) as caught:
        await send(message_id, last_try=False)
    assert caught.value.maybe_sent
    assert (await row(app_db, message_id)).status == "failed"
    assert "482913" not in written.getvalue()


async def test_a_broken_log_or_redis_never_stops_a_text(
    monkeypatch: pytest.MonkeyPatch, written: io.StringIO
) -> None:
    from redis.exceptions import ConnectionError as RedisDown

    class Down:
        def __getattr__(self, name: str) -> Any:
            raise RedisDown("down")

    net = Net(monkeypatch)
    monkeypatch.setattr(sms_tasks, "get_redis", lambda: Down())
    monkeypatch.setattr(
        sms_tasks, "task_session", lambda: (_ for _ in ()).throw(OSError("database down"))
    )
    await send(uuid.uuid4())
    assert len(net.main.requests) == 1 and "sms log not written" in written.getvalue()


def test_the_celery_task_retries_only_network_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    tries: list[bool] = []
    outcome: list[Exception] = [SmsNetworkError("could not connect")]

    async def deliver(*args: object, last_try: bool) -> None:
        tries.append(last_try)
        raise outcome[0]

    monkeypatch.setattr(sms_tasks, "deliver_sms", deliver)
    waits: list[float] = []
    real_retry = sms_tasks.send_sms.retry

    def retry(*args: Any, **kwargs: Any) -> Any:
        waits.append(kwargs["countdown"])
        return real_retry(*args, **kwargs)

    monkeypatch.setattr(sms_tasks.send_sms, "retry", retry)
    # run eagerly: Celery repeats the task at once, up to its limit
    result = sms_tasks.send_sms.apply(args=(PHONE, "Hi"))
    assert result.failed() and isinstance(result.result, SmsNetworkError | Retry)
    assert tries == [False, False, False, True] and waits == [5, 10, 20]

    tries.clear()
    outcome[0] = SmsError("refused")
    assert sms_tasks.send_sms.apply(args=(PHONE, "Hi")).failed()
    assert tries == [False]


# ---------------------------------------------------------------- the admin log


async def test_the_log_page_and_the_fifteen_minute_count(
    app_db: async_sessionmaker[AsyncSession],
) -> None:
    async with app_db() as session:
        service = build_notifications_service(session)
        ids = [uuid.uuid4() for _ in range(3)]
        for message_id in ids:
            await service.sms_started(
                message_id, phone=PHONE, template="order_placed", parts=1, provider="http"
            )
            await session.commit()
        await service.sms_attempted(ids[0], status="sent", provider="http")
        await service.sms_attempted(ids[1], status="failed", provider="http", error="x" * 900)
        await service.sms_attempted(uuid.uuid4(), status="sent", provider="http")  # unknown
        await session.commit()
        first = await service.sms_page(None, None, 2)
        assert [item.id for item in first.items] == [ids[2], ids[1]] and first.next_cursor
        rest = await service.sms_page(None, first.next_cursor, 2)
        assert [item.id for item in rest.items] == [ids[0]] and rest.next_cursor is None
        failed = await service.sms_page("failed", None, 20)
        assert [item.to_phone for item in failed.items] == ["+88017•••••678"]
        assert failed.items[0].error is not None and len(failed.items[0].error) == 500
        summary = await service.sms_summary()
        assert (summary.total, summary.failed, summary.failed_percent, summary.alert) == (
            3,
            1,
            33.3,
            True,
        )
        later = await service.sms_summary(failed.items[0].created_at.replace(year=2099))
        assert (later.total, later.failed_percent, later.alert) == (0, 0.0, False)


# ---------------------------------------------------------------- the check script


def check(**kwargs: Any) -> tuple[int, str]:
    options = {"yes": True, "fallback": False, **kwargs}
    return asyncio.run(sms_check.check(options.pop("to", PHONE), **options))


def test_the_check_script_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = Settings(_env_file=None)  # type: ignore[call-arg]
    monkeypatch.setattr(sms_check, "get_settings", lambda: fake)
    assert check()[0] == 2 and "SMS_PROVIDER" in check()[1]
    assert "SMS_FALLBACK_PROVIDER" in check(fallback=True)[1]
    net = Net(monkeypatch)
    monkeypatch.setattr(sms_check, "get_settings", lambda: net.settings)
    monkeypatch.setattr(sms_check, "get_sms_provider", net.provider)
    code, line = check(yes=False)
    assert code == 2 and "--yes" in line and "1712345678" not in line
    assert check(to="12345")[0] == 2
    assert net.main.requests == []


def test_the_check_script_sends_one_text(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    net = Net(monkeypatch)
    monkeypatch.setattr(sms_check, "get_settings", lambda: net.settings)
    monkeypatch.setattr(sms_check, "get_sms_provider", net.provider)
    monkeypatch.setattr(sms_check, "configure_logging", lambda: None)
    assert sms_check.main(["--to", "01712345678", "--yes"]) == 0
    assert len(net.main.requests) == 1
    said = capsys.readouterr().out
    assert "accepted" in said and KEY not in said and "1712345678" not in said
    net.main.body = "refused"
    assert sms_check.main(["--to", "01712345678", "--yes"]) == 1
    assert "NOT sent" in capsys.readouterr().out
    assert check(fallback=True)[0] == 0 and len(net.second.requests) == 1
