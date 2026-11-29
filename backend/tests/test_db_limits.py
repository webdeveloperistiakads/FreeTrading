"""Connection safety limits: what every connection starts with, the named exceptions, and the answer
a visitor gets when a limit stops a query.

Phase: D0
"""

import asyncio
from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings, get_settings
from app.core.db_limits import long_job, outside_wait, server_settings
from app.main import create_app
from app.workers import db as worker_db
from conftest import _test_url

SHOW = text(
    "SELECT current_setting('statement_timeout'), "
    "current_setting('idle_in_transaction_session_timeout'), current_setting('lock_timeout')"
)


@pytest_asyncio.fixture(loop_scope="session")
async def limited(db_engine: AsyncEngine) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        _test_url(), poolclass=NullPool, connect_args={"server_settings": server_settings()}
    )
    yield engine
    await engine.dispose()


def test_the_defaults() -> None:
    s = Settings(_env_file=None)
    assert server_settings(s) == {
        "statement_timeout": "30000",
        "idle_in_transaction_session_timeout": "15000",
        "lock_timeout": "5000",
    }


async def test_a_worker_connection_has_them(db_engine: AsyncEngine) -> None:
    async with worker_db.task_session() as session:
        assert tuple((await session.execute(SHOW)).one()) == ("30s", "15s", "5s")


async def test_the_exceptions_last_one_transaction(limited: AsyncEngine) -> None:
    async with AsyncSession(limited) as session:
        await long_job(session, "payouts.run")
        await outside_wait(session)
        assert tuple((await session.execute(SHOW)).one()) == ("5min", "2min", "5s")
        await session.commit()
        assert tuple((await session.execute(SHOW)).one()) == ("30s", "15s", "5s")
        with pytest.raises(ValueError, match="not in LONG_JOBS"):
            await long_job(session, "something.else")


async def test_a_slow_statement_is_stopped(
    limited: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "DB_JOB_STATEMENT_TIMEOUT_MS", 1000)
    async with AsyncSession(limited) as session:
        await long_job(session, "ledger.daily")
        with pytest.raises(DBAPIError) as stopped:
            await session.execute(text("SELECT pg_sleep(3)"))
    assert getattr(stopped.value.orig, "sqlstate", None) == "57014"


async def test_an_idle_transaction_is_ended_unless_it_waits_outside(
    db_engine: AsyncEngine,
) -> None:
    short = {**server_settings(), "idle_in_transaction_session_timeout": "300"}
    engine = create_async_engine(
        _test_url(), poolclass=NullPool, connect_args={"server_settings": short}
    )
    try:
        async with AsyncSession(engine) as session:
            await outside_wait(session)
            await asyncio.sleep(0.6)
            assert await session.scalar(text("SELECT 1")) == 1
        async with AsyncSession(engine) as session:
            await session.execute(text("SELECT 1"))
            await asyncio.sleep(0.6)
            with pytest.raises(DBAPIError):
                await session.execute(text("SELECT 1"))
    finally:
        await engine.dispose()


@pytest.mark.parametrize(("state", "status"), [("55P03", 503), ("40P01", 503), ("23505", 500)])
async def test_the_visitor_is_told_to_try_again(state: str, status: int) -> None:
    class Stopped(Exception):
        sqlstate = state

    app = create_app()

    @app.get("/boom")
    async def boom() -> None:
        raise DBAPIError("SELECT secret", {}, Stopped())

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        response = await http.get("/boom")
    assert response.status_code == status
    assert "secret" not in response.text
    if status == 503:
        assert response.json()["error"]["code"] == "database_busy"
        assert response.headers["Retry-After"] == "2"
