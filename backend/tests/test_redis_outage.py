"""Redis or the task queue unreachable: an order is still placed, fast, and its follow-up work
(the text message, the invoice) is queued later by the beat job.

Phase: D (Redis outage)
"""

import socket
import time
from collections.abc import Iterator
from typing import Any

import pytest
from celery import Task
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import redis as redis_module
from app.core.config import get_settings
from app.event_handlers import register_all
from app.workers import publish
from app.workers.celery_app import celery_app
from app.workers.db import task_session
from app.workers.tasks.invoices import build_invoice_pdf
from app.workers.tasks.redeliver import run_redeliver
from app.workers.tasks.search_index import update_product_index
from app.workers.tasks.sms import send_sms
from conftest import LoggedIn
from tests.factories.checkout import fill, idempotency, make_buyer


def closed_port() -> int:
    """A port nothing listens on."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(params=["refused", "silent"])
def dead_server(request: pytest.FixtureRequest) -> Iterator[str]:
    """An address that refuses the connection, or takes it and never answers."""
    if request.param == "refused":
        yield f"redis://127.0.0.1:{closed_port()}"
        return
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen(100)
        yield f"redis://127.0.0.1:{s.getsockname()[1]}"


async def kept() -> list[tuple[str, list[Any]]]:
    async with task_session() as session:
        rows = await session.execute(
            text("SELECT name, args FROM deferred_tasks ORDER BY created_at, id")
        )
        return [(name, args) for name, args in rows.all()]


async def clear() -> None:
    async with task_session() as session:
        await session.execute(text("DELETE FROM deferred_tasks"))


def take_everything_down(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    # the real publishing of Celery, not the stand-ins of the other tests
    for task in (send_sms, build_invoice_pdf, update_product_index):
        monkeypatch.setattr(task, "delay", Task.delay.__get__(task))
    monkeypatch.setattr(celery_app.conf, "broker_url", f"{url}/1")
    monkeypatch.setattr(celery_app.conf, "result_backend", f"{url}/2")
    celery_app.close()  # forget connections made with the working address
    monkeypatch.setattr(get_settings(), "REDIS_URL", f"{url}/0")
    redis_module.set_redis(None)


async def test_an_order_is_placed_quickly_and_the_rest_follows_later(
    customer_user: LoggedIn,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    dead_server: str,
) -> None:
    register_all()
    buyer = await make_buyer(db_session, customer_user.user.id)
    await fill(db_session, buyer)
    http = customer_user.client
    address = {"address_id": str(buyer.address_id)}
    total = (await http.post("/api/v1/checkout/quote", json=address)).json()["total_poisha"]
    await clear()
    publish.reset()
    try:
        with monkeypatch.context() as outage:
            take_everything_down(outage, dead_server)
            began = time.perf_counter()
            r = await http.post(
                "/api/v1/checkout/place",
                json={**address, "expected_total_poisha": total},
                headers=idempotency(),
            )
            seconds = time.perf_counter() - began
        celery_app.close()
        print(f"RESULT order placed in {seconds:.2f}s")
        assert r.status_code == 201, r.text
        assert seconds < 3

        waiting = await kept()
        names = [name for name, _ in waiting]
        assert "sms.send_sms" in names and "invoices.build_invoice_pdf" in names, names

        sent: list[tuple[str, list[Any], str]] = []
        monkeypatch.setattr(
            celery_app,
            "send_task",
            lambda name, args, task_id: sent.append((name, args, task_id)),
        )
        assert await run_redeliver() == len(waiting)
        assert [(name, args) for name, args, _ in sent] == waiting
        assert await kept() == []
        assert await run_redeliver() == 0  # nothing is queued twice
    finally:
        publish.reset()
        redis_module.set_redis(None)
        await clear()


async def test_one_slow_answer_does_not_switch_redis_off() -> None:
    breaker = redis_module._Breaker()
    answers = iter([False, True, False, False])

    async def call() -> str:
        if not next(answers):
            raise RedisConnectionError("slow")
        return "ok"

    with pytest.raises(RedisConnectionError, match="slow"):
        await breaker.run(call)
    assert await breaker.run(call) == "ok"  # tried again at once
    for _ in range(2):
        with pytest.raises(RedisConnectionError, match="slow"):
            await breaker.run(call)
    with pytest.raises(RedisConnectionError, match="not trying yet"):
        await breaker.run(call)


async def test_a_task_stays_kept_while_the_queue_is_still_down(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await clear()
    try:
        async with task_session() as session:
            await session.execute(
                text(
                    "INSERT INTO deferred_tasks (id, name, args) "
                    "VALUES (gen_random_uuid(), 'invoices.build_invoice_pdf', '[\"x\"]')"
                )
            )

        def down(*args: Any, **kwargs: Any) -> None:
            raise ConnectionError("no broker")

        monkeypatch.setattr(celery_app, "send_task", down)
        assert await run_redeliver() == 0
        assert len(await kept()) == 1
    finally:
        await clear()


async def test_a_login_code_is_never_kept(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await clear()
    publish.reset()

    def down(*args: Any) -> None:
        raise ConnectionError("no broker")

    monkeypatch.setattr(send_sms, "delay", down)
    try:
        assert not await publish.queue(send_sms, "+8801700000000", "123456", "otp", keep=False)
        assert await kept() == []
    finally:
        publish.reset()
