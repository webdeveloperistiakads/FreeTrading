"""The read replica gate: when the replica is dead (a closed port) or too far behind, reads go to
the main database and nothing answers with an error. And only reading pages use the replica.

Phase: D8
"""

import socket
from collections.abc import AsyncIterator
from typing import Any

import pytest
import pytest_asyncio
from fastapi.routing import iter_route_contexts
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core import database
from app.core.config import get_settings
from app.core.db_limits import long_job
from app.core.replica import ReadSession, ReplicaGate, judge, replica_failed
from app.main import create_app
from conftest import LoggedIn


def closed_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@pytest_asyncio.fixture(loop_scope="session")
async def dead() -> AsyncIterator[AsyncEngine]:
    url = f"postgresql+asyncpg://nobody:x@127.0.0.1:{closed_port()}/nothing"
    engine = database.make_read_engine(url)
    yield engine
    await engine.dispose()


def gate_for(replica: AsyncEngine, primary: AsyncEngine, check_seconds: float = 0) -> ReplicaGate:
    return ReplicaGate(
        replica, primary, max_lag_seconds=30, check_seconds=check_seconds, timeout_seconds=3
    )


def use_replica(
    monkeypatch: pytest.MonkeyPatch, replica: AsyncEngine, primary: AsyncEngine, gate: ReplicaGate
) -> async_sessionmaker[ReadSession]:
    sessions = database.read_sessions(replica, primary, gate)
    monkeypatch.setattr(database, "ReadSessionLocal", sessions)
    monkeypatch.setattr(database, "replica", gate)
    return sessions


@pytest.mark.parametrize(
    ("standby", "same", "behind", "age", "usable", "lag"),
    [
        (True, False, 0, 900.0, True, 0.0),  # all applied, however long ago the last change was
        (True, False, -5, None, True, 0.0),
        (True, False, 1000, 2.0, True, 2.0),
        (True, False, 1000, 30.0, True, 30.0),
        (True, False, 1000, 30.1, False, 30.1),
        (True, False, 1000, None, False, None),
        (True, False, None, 1.0, False, None),
        (False, True, None, None, True, 0.0),  # a read only account on the main database
        (False, False, None, None, False, None),  # another server that follows nothing
    ],
)
def test_the_lag_rule(
    standby: bool,
    same: bool,
    behind: float | None,
    age: float | None,
    usable: bool,
    lag: float | None,
) -> None:
    verdict = judge(
        standby=standby,
        same_server=same,
        behind_bytes=behind,
        age_seconds=age,
        limit_seconds=30,
    )
    assert (verdict.usable, verdict.lag_seconds) == (usable, lag)


def test_the_default_lag_limit_is_30_seconds() -> None:
    assert type(get_settings()).model_fields["DB_REPLICA_MAX_LAG_SECONDS"].default == 30


def test_only_the_replica_being_in_trouble_moves_a_read() -> None:
    def error(state: str) -> DBAPIError:
        orig = type("Orig", (Exception,), {"sqlstate": state})()
        return DBAPIError("SELECT 1", {}, orig)

    for state in ("40001", "57P01", "57P03", "08006"):
        assert replica_failed(error(state)), state
    for state in ("57014", "42601", "23505", "25006"):
        assert not replica_failed(error(state)), state
    assert replica_failed(ConnectionRefusedError()) and replica_failed(TimeoutError())
    assert not replica_failed(ValueError())


async def test_a_dead_replica_is_not_used(
    db_engine: AsyncEngine,
    db_session: AsyncSession,
    dead: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gate = gate_for(dead, db_engine)
    use_replica(monkeypatch, dead, db_engine, gate)
    chosen = [s async for s in database.get_read_db(db_session)]
    assert chosen == [db_session]
    assert not gate.verdict.usable and "does not answer" in gate.verdict.reason


async def test_the_replica_is_asked_only_now_and_then(
    db_engine: AsyncEngine, dead: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate = gate_for(dead, db_engine, check_seconds=60)
    asked = 0
    real = gate._ask

    async def counted() -> object:
        nonlocal asked
        asked += 1
        return await real()

    monkeypatch.setattr(gate, "_ask", counted)
    for _ in range(5):
        assert not await gate.usable()
    assert asked == 1


async def test_the_same_server_may_be_read(db_engine: AsyncEngine) -> None:
    gate = gate_for(db_engine, db_engine)
    verdict = await gate.look()
    assert verdict.usable and verdict.lag_seconds == 0


async def test_a_read_on_a_replica_that_dies_is_asked_again_on_the_main_database(
    db_engine: AsyncEngine, dead: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate = gate_for(dead, db_engine, check_seconds=60)
    sessions = use_replica(monkeypatch, dead, db_engine, gate)
    async with sessions() as session:
        await long_job(session, "reports.export")
        assert session.on_primary
        assert await session.scalar(text("SELECT 1")) == 1
        assert (await session.execute(text("SELECT 2"))).scalar_one() == 2
        assert (await session.scalars(text("SELECT 3"))).one() == 3
        # the report's longer time limit came along
        limit = await session.scalar(text("SELECT current_setting('statement_timeout')"))
        assert limit == "5min"
    assert "failed during a read" in gate.verdict.reason


async def test_a_slow_or_wrong_query_is_not_run_twice(db_engine: AsyncEngine) -> None:
    sessions = database.read_sessions(db_engine, db_engine, gate_for(db_engine, db_engine))
    async with sessions() as session:
        with pytest.raises(DBAPIError):
            await session.execute(text("SELECT nothing_here"))
        assert not session.on_primary


async def test_every_report_and_list_answers_with_the_replica_dead(
    db_engine: AsyncEngine,
    db_session: AsyncSession,
    admin_user: LoggedIn,
    dead: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    use_replica(monkeypatch, dead, db_engine, gate_for(dead, db_engine))
    for path in READS_FROM_THE_REPLICA:
        answer = await admin_user.client.get(path)
        assert answer.status_code == 200, f"{path}: {answer.text}"


READS_FROM_THE_REPLICA = {
    "/api/v1/admin/audit",
    "/api/v1/admin/audit-logs",
    "/api/v1/admin/reports/summary",
    "/api/v1/admin/reports/orders.csv",
    "/api/v1/admin/reports/ledger.csv",
    "/api/v1/admin/sms-messages",
    "/api/v1/admin/sms-messages/summary",
}


def _uses_the_replica(dependant: Any) -> bool:
    return any(
        d.call is database.get_read_db or _uses_the_replica(d) for d in dependant.dependencies
    )


def test_only_these_reading_pages_use_the_replica() -> None:
    """Orders, money writes and every list somebody acts on read the main database. A new page
    that reads the replica must be added here, after checking it can stand being 30 s old."""
    found = {}
    for context in iter_route_contexts(create_app().routes):
        dependant = getattr(context, "dependant", None)
        if dependant is not None and _uses_the_replica(dependant):
            found[context.path] = set(context.methods or ())
    assert set(found) == READS_FROM_THE_REPLICA
    assert all(methods == {"GET"} for methods in found.values())
