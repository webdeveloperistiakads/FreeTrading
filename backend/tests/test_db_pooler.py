"""The app with the prepared statement cache off, as it must run behind a transaction pooler.

PgBouncer itself is not installed here: this proves the app needs no kept prepared statement.

Phase: D5 (preparation)
"""

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.core.config import get_settings
from app.core.db_limits import connect_args, long_job
from app.modules.ledger.dependencies import build_ledger_service
from app.workers.db import task_session
from conftest import _test_url
from tests.factories.money import delivered, staff
from tests.factories.seller import make_world


@pytest_asyncio.fixture(loop_scope="session")
async def uncached(db_engine: AsyncEngine) -> AsyncIterator[AsyncEngine]:
    settings = get_settings().model_copy(update={"DB_PREPARED_STATEMENT_CACHE_SIZE": 0})
    engine = create_async_engine(_test_url(), pool_size=1, connect_args=connect_args(settings))
    yield engine
    await engine.dispose()


def test_the_setting_turns_both_caches_off() -> None:
    off = connect_args(get_settings().model_copy(update={"DB_PREPARED_STATEMENT_CACHE_SIZE": 0}))
    assert off["prepared_statement_cache_size"] == 0 and off["statement_cache_size"] == 0
    names = off["prepared_statement_name_func"]
    assert names() != names()
    on = connect_args(get_settings().model_copy(update={"DB_PREPARED_STATEMENT_CACHE_SIZE": 100}))
    assert "statement_cache_size" not in on and "prepared_statement_name_func" not in on


async def test_orders_and_money_work_without_kept_statements(uncached: AsyncEngine) -> None:
    async with uncached.connect() as conn:
        outer = await conn.begin()
        async with AsyncSession(
            conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session:
            world = await make_world(session)
            for _ in range(3):  # the same statements again and again
                await delivered(session, world)
            admin = await staff(session)
            await long_job(session, "reports.export")
            await build_ledger_service(session).run_payouts(admin)
            entries = await session.scalar(text("SELECT count(*) FROM seller_ledger_entries"))
            assert entries and entries >= 3
            names = (
                await session.execute(text("SELECT name FROM pg_prepared_statements"))
            ).scalars()
            # nothing carries the numbered names two clients of one server connection would share
            assert all(name.startswith("__freya_") for name in names)
        await outer.rollback()


async def test_a_task_session_works_without_kept_statements(
    db_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "app.core.db_limits.get_settings",
        lambda: get_settings().model_copy(update={"DB_PREPARED_STATEMENT_CACHE_SIZE": 0}),
    )
    async with task_session() as session:
        for _ in range(3):
            assert await session.scalar(text("SELECT 1")) == 1
        await session.commit()
        assert await session.scalar(text("SHOW lock_timeout")) == "5s"
