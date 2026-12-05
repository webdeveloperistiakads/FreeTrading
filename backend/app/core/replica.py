"""When the read replica may be used, and what happens when it may not (docs/db-replica.md).

Phase: D8

The gate asks, at most once every DB_REPLICA_CHECK_SECONDS, how far the replica is behind. It is
used only when it answers in time and is at most DB_REPLICA_MAX_LAG_SECONDS behind. Otherwise reads
go to the main database, with no error. A replica that fails in the middle of a read is answered
the same way: the read is asked again on the main database (ReadSession).
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, InterfaceError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.db_limits import long_job

logger = logging.getLogger("freya.replica")

# What PostgreSQL answers when the replica, not the query, is the trouble: it is shutting down or
# starting, or it cancelled a read to catch up with the main database (40001 on a standby).
REPLICA_SQLSTATES = frozenset({"40001", "40P01", "57P01", "57P02", "57P03", "58000", "XX000"})

PRIMARY_SQL = text(
    "SELECT pg_current_wal_lsn()::text AS position, pg_postmaster_start_time() AS started"
)
REPLICA_SQL = text(
    "SELECT pg_is_in_recovery() AS standby, pg_postmaster_start_time() AS started, "
    "CASE WHEN pg_is_in_recovery() THEN "
    "  pg_wal_lsn_diff(cast(cast(:position AS text) AS pg_lsn), pg_last_wal_replay_lsn()) "
    "END AS behind_bytes, "
    "extract(epoch FROM clock_timestamp() - pg_last_xact_replay_timestamp()) AS age"
)


@dataclass(frozen=True)
class Verdict:
    usable: bool
    lag_seconds: float | None  # None: not known
    reason: str


def judge(
    *,
    standby: bool,
    same_server: bool,
    behind_bytes: float | None,
    age_seconds: float | None,
    limit_seconds: float,
) -> Verdict:
    """May reads go there? `age_seconds` is the age of the last change the replica applied: when it
    has not applied everything, that is how far behind it may be."""
    if not standby:
        # the same server with a read only account (development) is never behind; any other
        # server that is not a standby has stopped following (promoted, or the wrong address)
        if same_server:
            return Verdict(True, 0.0, "the same server")
        return Verdict(False, None, "not a replica of the main database")
    if behind_bytes is not None and behind_bytes <= 0:
        return Verdict(True, 0.0, "up to date")
    if behind_bytes is None or age_seconds is None:
        return Verdict(False, None, "it has applied nothing yet")
    lag = max(float(age_seconds), 0.0)
    if lag > limit_seconds:
        return Verdict(False, lag, "too far behind")
    return Verdict(True, lag, "a little behind")


def replica_failed(exc: BaseException) -> bool:
    """Whether this error is worth asking the main database instead. A slow query that ran into
    its time limit is not: it would only be slow twice."""
    if isinstance(exc, OSError | TimeoutError):
        return True
    if isinstance(exc, InterfaceError):
        return True
    if isinstance(exc, DBAPIError):
        state = getattr(exc.orig, "sqlstate", None)
        return (
            exc.connection_invalidated
            or state in REPLICA_SQLSTATES
            or str(state or "").startswith("08")
        )
    return False


class ReplicaGate:
    def __init__(
        self,
        replica: AsyncEngine,
        primary: AsyncEngine,
        *,
        max_lag_seconds: float,
        check_seconds: float,
        timeout_seconds: float,
    ) -> None:
        self.replica = replica
        self.primary = primary
        self.max_lag_seconds = max_lag_seconds
        self.check_seconds = check_seconds
        self.timeout_seconds = timeout_seconds
        self.verdict = Verdict(False, None, "not looked yet")
        self._checked: float | None = None
        self._looking: asyncio.Task[Verdict] | None = None

    async def usable(self) -> bool:
        return (await self.look()).usable

    async def look(self) -> Verdict:
        """The last answer while it is fresh. Requests that arrive during a check share it."""
        if self._checked is not None and time.monotonic() - self._checked < self.check_seconds:
            return self.verdict
        loop = asyncio.get_running_loop()
        if self._looking is None or self._looking.done() or self._looking.get_loop() is not loop:
            self._looking = loop.create_task(self._check())
        return await asyncio.shield(self._looking)

    async def _check(self) -> Verdict:
        try:
            verdict = await asyncio.wait_for(self._ask(), self.timeout_seconds)
        except Exception as exc:  # whatever is wrong, the main database answers instead
            verdict = Verdict(False, None, f"does not answer ({type(exc).__name__})")
        self._set(verdict)
        return verdict

    async def _ask(self) -> Verdict:
        async with self.primary.connect() as conn:
            main = (await conn.execute(PRIMARY_SQL)).one()
        async with self.replica.connect() as conn:
            row = (await conn.execute(REPLICA_SQL, {"position": main.position})).one()
        return judge(
            standby=row.standby,
            same_server=row.started == main.started,
            behind_bytes=None if row.behind_bytes is None else float(row.behind_bytes),
            age_seconds=None if row.age is None else float(row.age),
            limit_seconds=self.max_lag_seconds,
        )

    def mark_down(self, why: str) -> None:
        self._set(Verdict(False, None, f"failed during a read ({why})"))

    def _set(self, verdict: Verdict) -> None:
        if verdict.usable != self.verdict.usable or self._checked is None:
            logger.log(
                logging.INFO if verdict.usable else logging.WARNING,
                "reads use the replica" if verdict.usable else "reads use the main database",
                extra={"reason": verdict.reason, "lag_seconds": verdict.lag_seconds},
            )
        self.verdict = verdict
        self._checked = time.monotonic()


class ReadSession(AsyncSession):
    """A read only session on the replica that goes over to the main database when the replica
    fails under it. Made by a sessionmaker with info={"gate": ..., "fallback": engine}."""

    on_primary = False

    async def execute(self, *args: Any, **kwargs: Any) -> Any:
        return await self._read(super().execute, *args, **kwargs)

    async def scalar(self, *args: Any, **kwargs: Any) -> Any:
        return await self._read(super().scalar, *args, **kwargs)

    async def scalars(self, *args: Any, **kwargs: Any) -> Any:
        return await self._read(super().scalars, *args, **kwargs)

    async def get(self, *args: Any, **kwargs: Any) -> Any:
        return await self._read(super().get, *args, **kwargs)

    async def _read(self, method: Callable[..., Awaitable[Any]], *args: Any, **kwargs: Any) -> Any:
        try:
            return await method(*args, **kwargs)
        except Exception as exc:
            if self.on_primary or not replica_failed(exc):
                raise
            await self._go_to_primary(type(exc).__name__)
            return await method(*args, **kwargs)

    async def _go_to_primary(self, why: str) -> None:
        gate: ReplicaGate | None = self.info.get("gate")
        if gate is not None:
            gate.mark_down(why)
        fallback: AsyncEngine = self.info["fallback"]
        await self.invalidate()
        self.on_primary = True
        self.bind = fallback
        self.sync_session.bind = fallback.sync_engine
        job = self.info.get("long_job")
        if job:  # the longer time limit was for the replica's transaction: ask again here
            await long_job(self, job)
