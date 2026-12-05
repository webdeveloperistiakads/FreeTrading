"""Numbers for monitoring, in the Prometheus text format. Nothing to install.

Phase: D10

The API runs several processes and the workers run apart from it, so the totals live in Redis:
each process counts in memory and adds what it counted to Redis every few seconds (flush). A
request never waits for Redis because of a number. While Redis is down the counts stay in memory.

Never put anything about a person into a label: labels are route templates ("/orders/{number}",
not the address that was asked for), methods, status codes and fixed words.
"""

import asyncio
import logging
import os
import socket
import time
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from redis.exceptions import RedisError
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import AsyncAdaptedQueuePool

from app.core.config import get_settings
from app.core.redis import get_redis

logger = logging.getLogger("freya.metrics")

COUNTERS_KEY = "metrics:counters"
SHARED_KEY = "metrics:shared"  # last value wins (the payout run)
PROCESS_PREFIX = "metrics:process:"
PROCESS_SECONDS = 60  # a process that stopped drops out after this
FLUSH_SECONDS = 10.0
BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"})

REQUESTS = "freya_http_requests_total"
LATENCY = "freya_http_request_duration_seconds"
SLOW_QUERIES = "freya_db_slow_queries_total"
ORDERS = "freya_orders_placed_total"
FAILED_LOGINS = "freya_failed_logins_total"
LOGIN_REASONS = ("no_account", "no_password", "wrong_password", "wrong_code", "blocked")

PAYOUT_STARTED = "freya_payout_run_started_timestamp_seconds"
PAYOUT_FINISHED = "freya_payout_run_finished_timestamp_seconds"
PAYOUT_SECONDS = "freya_payout_run_duration_seconds"
PAYOUT_OK = "freya_payout_run_ok"

# name -> (type, help)
FAMILIES: dict[str, tuple[str, str]] = {
    REQUESTS: ("counter", "Requests answered, by route, method and status."),
    LATENCY: ("histogram", "Time to answer a request, by route and method."),
    SLOW_QUERIES: ("counter", "Database queries slower than SLOW_QUERY_MS."),
    ORDERS: ("counter", "Orders placed."),
    FAILED_LOGINS: ("counter", "Logins refused, by reason."),
    PAYOUT_STARTED: ("gauge", "When the payout run that is going on began; 0 when none is."),
    PAYOUT_FINISHED: ("gauge", "When the last payout run ended."),
    PAYOUT_SECONDS: ("gauge", "How long the last payout run took."),
    PAYOUT_OK: ("gauge", "1 when the last payout run ended well, 0 when it failed."),
    "freya_db_pool_in_use": ("gauge", "Database connections a process is using now."),
    "freya_db_pool_waiting": ("gauge", "Requests waiting for a database connection."),
    "freya_db_pool_limit": ("gauge", "The most connections a process may open."),
    "freya_database_up": ("gauge", "1 when the database answers."),
    "freya_redis_up": ("gauge", "1 when Redis answers."),
    "freya_database_connections": ("gauge", "Connections open on the whole database server."),
    "freya_database_max_connections": ("gauge", "The server's max_connections."),
    "freya_database_cache_hit_ratio": ("gauge", "Share of blocks found in memory, 0 to 1."),
    "freya_migration_up_to_date": ("gauge", "1 when the database has the newest migration."),
    "freya_deferred_tasks": ("gauge", "Background tasks kept because the queue was down."),
    "freya_deferred_tasks_oldest_seconds": ("gauge", "Age of the oldest kept task."),
    "freya_celery_queue_length": ("gauge", "Tasks waiting in the Celery queue."),
    "freya_sms_messages": ("gauge", "Texts logged in the last window, by status."),
    "freya_partitions_missing": (
        "gauge",
        "Monthly partitions of this month and the next 3 that do not exist.",
    ),
    "freya_replica_usable": ("gauge", "1 when reports read the replica, 0 when the main database."),
    "freya_replica_lag_seconds": ("gauge", "How far behind the replica may be, when known."),
}

_pending: defaultdict[str, float] = defaultdict(float)


def sample(name: str, **labels: str) -> str:
    """The line name of one sample: name{a="1",b="2"}."""
    if not labels:
        return name
    inside = ",".join(
        f'{key}="{value.replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))}"'
        for key, value in labels.items()
    )
    return f"{name}{{{inside}}}"


def count(name: str, amount: float = 1.0, **labels: str) -> None:
    _pending[sample(name, **labels)] += amount


def observe_request(method: str, route: str, status: int, seconds: float) -> None:
    method = method if method in METHODS else "OTHER"
    count(REQUESTS, method=method, route=route, status=str(status))
    for bucket in BUCKETS:
        count(
            f"{LATENCY}_bucket",
            float(seconds <= bucket),
            method=method,
            route=route,
            le=str(bucket),
        )
    count(f"{LATENCY}_bucket", method=method, route=route, le="+Inf")
    count(f"{LATENCY}_sum", seconds, method=method, route=route)
    count(f"{LATENCY}_count", method=method, route=route)


def pending() -> dict[str, float]:
    return dict(_pending)


def reset() -> None:
    """For tests."""
    _pending.clear()


# ---------------------------------------------------------------------- the database pool
class CountingPool(AsyncAdaptedQueuePool):
    """The usual pool, which also knows how many callers are waiting for a connection."""

    waiting = 0

    @property
    def limit(self) -> int:
        return self.size() + max(self._max_overflow, 0)

    def _do_get(self) -> Any:
        if self._max_overflow < 0 or self.checkedout() < self.limit:
            return super()._do_get()
        self.waiting += 1
        try:
            return super()._do_get()
        finally:
            self.waiting -= 1


def pool_gauges(pool: Any) -> dict[str, float]:
    if not isinstance(pool, CountingPool):
        return {}
    return {
        "freya_db_pool_in_use": pool.checkedout(),
        "freya_db_pool_waiting": pool.waiting,
        "freya_db_pool_limit": pool.limit,
    }


def process_name() -> str:
    return f"{socket.gethostname()}:{os.getpid()}"


# ---------------------------------------------------------------------- slow queries
def _before_query(
    conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: bool
) -> None:
    if context is not None:
        context._freya_began = time.perf_counter()


def _note_query(context: Any) -> None:
    began = getattr(context, "_freya_began", None)
    if began is None:
        return
    context._freya_began = None
    if (time.perf_counter() - began) * 1000 >= get_settings().SLOW_QUERY_MS:
        count(SLOW_QUERIES)


def _after_query(
    conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: bool
) -> None:
    _note_query(context)


def _failed_query(error: Any) -> None:
    # a query stopped by the statement or lock timeout was slow too
    _note_query(error.execution_context)


# every engine of this process, the workers' too
event.listen(Engine, "before_cursor_execute", _before_query)
event.listen(Engine, "after_cursor_execute", _after_query)
event.listen(Engine, "handle_error", _failed_query)


# ---------------------------------------------------------------------- Redis
async def flush(gauges: dict[str, float] | None = None) -> bool:
    """Add what this process counted to the totals in Redis, and note its own gauges. False when
    Redis could not be reached; the counts are then kept for the next time."""
    taken = dict(_pending)
    _pending.clear()
    try:
        redis = get_redis()
        async with redis.pipeline(transaction=True) as pipe:
            for field, amount in taken.items():
                pipe.hincrbyfloat(COUNTERS_KEY, field, amount)
            if gauges:
                key = PROCESS_PREFIX + process_name()
                pipe.hset(key, mapping={name: str(value) for name, value in gauges.items()})
                pipe.expire(key, PROCESS_SECONDS)
            if taken or gauges:
                await pipe.execute()
    except RedisError:
        for field, amount in taken.items():
            _pending[field] += amount
        return False
    return True


async def flush_forever(gauges: Any) -> None:
    """The API's background loop. `gauges` returns this process's gauges."""
    while True:
        await asyncio.sleep(FLUSH_SECONDS)
        try:
            await flush(gauges())
        except Exception:  # numbers must never take the process down
            logger.exception("metrics were not written")


async def set_shared(values: dict[str, float]) -> None:
    try:
        await get_redis().hset(
            SHARED_KEY, mapping={name: str(value) for name, value in values.items()}
        )
    except RedisError:
        logger.warning("metrics were not written", extra={"values": list(values)})


@asynccontextmanager
async def timed_payout_run() -> AsyncIterator[None]:
    """Note when a payout run began, how long it took and whether it ended well. A run that was
    killed leaves its start time behind, which raises the "payout run too long" alert."""
    await set_shared({PAYOUT_STARTED: time.time()})
    began = time.perf_counter()
    ok = False
    try:
        yield
        ok = True
    finally:
        await set_shared(
            {
                PAYOUT_STARTED: 0,
                PAYOUT_FINISHED: time.time(),
                PAYOUT_SECONDS: round(time.perf_counter() - began, 3),
                PAYOUT_OK: int(ok),
            }
        )


async def stored() -> dict[str, float]:
    """The totals, the shared gauges and every living process's gauges. Raises RedisError."""
    redis = get_redis()
    totals = await redis.hgetall(COUNTERS_KEY)
    found = {str(name): float(value) for name, value in totals.items()}
    for name, value in (await redis.hgetall(SHARED_KEY)).items():
        found[str(name)] = float(value)
    keys = sorted([key async for key in redis.scan_iter(f"{PROCESS_PREFIX}*", count=1000)])
    for key in keys:
        process = str(key).removeprefix(PROCESS_PREFIX)
        for name, value in (await redis.hgetall(key)).items():
            found[sample(str(name), process=process)] = float(value)
    return found


# ---------------------------------------------------------------------- text
def _family(line_name: str) -> str:
    name = line_name.split("{", 1)[0]
    if name.startswith(LATENCY):
        return LATENCY
    return name


def _order(line_name: str) -> tuple[str, float]:
    """Histogram buckets in the order of their limit."""
    if "_bucket{" not in line_name:
        return line_name, 0.0
    before, limit = line_name.split(',le="', 1)
    return before, float(limit.split('"', 1)[0])


def _number(value: float) -> str:
    return str(int(value)) if value == int(value) else repr(value)


def render(samples: dict[str, float]) -> str:
    grouped: defaultdict[str, list[str]] = defaultdict(list)
    for line_name in samples:
        grouped[_family(line_name)].append(line_name)
    lines: list[str] = []
    for family, (kind, text) in FAMILIES.items():
        if family not in grouped:
            continue
        lines += [f"# HELP {family} {text}", f"# TYPE {family} {kind}"]
        lines += [f"{n} {_number(samples[n])}" for n in sorted(grouped[family], key=_order)]
    return "\n".join(lines) + "\n"
