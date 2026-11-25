import uuid
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import DbSession
from app.core import events
from app.core.errors import AppError
from app.main import create_app
from app.modules.admin.models import AuditLog


async def test_publish_outside_a_request_runs_handlers_now() -> None:
    seen: list[dict[str, Any]] = []

    async def handler(payload: dict[str, Any]) -> None:
        seen.append(payload)

    events.subscribe("order_placed", handler)
    await events.publish("order_placed", {"id": 1})
    assert seen == [{"id": 1}]


async def test_events_wait_for_flush_and_are_dropped_on_discard() -> None:
    seen: list[str] = []

    async def handler(payload: dict[str, Any]) -> None:
        seen.append(payload["n"])

    events.subscribe("e", handler)
    pending = events.start_collecting()
    await events.publish("e", {"n": "a"})
    assert seen == []
    await events.flush(pending)
    assert seen == ["a"]

    pending = events.start_collecting()
    await events.publish("e", {"n": "b"})
    events.discard(pending)
    assert seen == ["a"]


async def test_failing_handler_does_not_stop_others() -> None:
    seen: list[str] = []

    async def bad(payload: dict[str, Any]) -> None:
        raise RuntimeError("boom")

    async def good(payload: dict[str, Any]) -> None:
        seen.append("ok")

    events.subscribe("e", bad)
    events.subscribe("e", good)
    await events.publish("e", {})
    assert seen == ["ok"]


async def test_handlers_run_after_commit_and_not_after_rollback(
    app_db: async_sessionmaker[AsyncSession],
) -> None:
    app = create_app()
    visible_at_handler_time: list[int] = []

    async def handler(payload: dict[str, Any]) -> None:
        async with app_db() as other_connection:
            count = await other_connection.scalar(select(func.count()).select_from(AuditLog))
            visible_at_handler_time.append(int(count or 0))

    events.subscribe("thing_changed", handler)

    @app.post("/_ok")
    async def ok(session: DbSession) -> dict[str, bool]:
        session.add(AuditLog(action="a", entity_type="t", entity_id=str(uuid.uuid4())))
        await events.publish("thing_changed", {})
        return {"ok": True}

    @app.post("/_fail")
    async def fail(session: DbSession) -> None:
        session.add(AuditLog(action="b", entity_type="t"))
        await events.publish("thing_changed", {})
        raise AppError("nope", "No.", 409)

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        assert (await http.post("/_ok")).status_code == 200
        assert visible_at_handler_time == [1]  # the row was already committed
        assert (await http.post("/_fail")).status_code == 409
    assert visible_at_handler_time == [1]  # no second call: rolled back, event dropped
