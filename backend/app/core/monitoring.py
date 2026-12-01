"""What /health/deep and /metrics read from the database, Redis and the queue. Reads only.

Phase: D10

Every look has a short time limit and a failure is reported as "down", never raised: the page must
answer during an outage, which is when it is needed.
"""

import asyncio
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core import database, metrics, partitions
from app.core.config import get_settings

VERSION = "0.1.0"
LOOK_SECONDS = 3.0
OLD_TASK_SECONDS = 10 * 60  # a kept task older than this makes the health "degraded"
CELERY_QUEUE = "celery"
SMS_WINDOWS = {"15m": "15 minutes", "24h": "24 hours"}
SMS_STATUSES = ("queued", "sent", "failed")

_ROOT = Path(__file__).resolve().parents[2]


@lru_cache
def newest_migration() -> str | None:
    """The newest migration this code knows."""
    from alembic.script import ScriptDirectory

    try:
        return ScriptDirectory(str(_ROOT / "migrations")).get_current_head()
    except Exception:
        return None


async def _database_numbers(engine: AsyncEngine) -> dict[str, Any]:
    began = time.perf_counter()
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
        found: dict[str, Any] = {"latency_ms": round((time.perf_counter() - began) * 1000, 1)}
        row = (
            await conn.execute(
                text(
                    "SELECT count(*), coalesce(extract(epoch FROM now() - min(created_at)), 0) "
                    "FROM deferred_tasks"
                )
            )
        ).one()
        found["deferred"], found["oldest_seconds"] = int(row[0]), float(row[1])
        row = (
            await conn.execute(
                text(
                    "SELECT (SELECT coalesce(sum(numbackends), 0) FROM pg_stat_database), "
                    "current_setting('max_connections')::int, "
                    "(SELECT blks_hit::float8 / nullif(blks_hit + blks_read, 0) "
                    " FROM pg_stat_database WHERE datname = current_database())"
                )
            )
        ).one()
        found["connections"], found["max_connections"] = int(row[0]), int(row[1])
        found["cache_hit_ratio"] = float(row[2]) if row[2] is not None else None
        sms: dict[str, dict[str, int]] = {}
        for window, interval in SMS_WINDOWS.items():
            rows = await conn.execute(
                text(
                    "SELECT status, count(*) FROM sms_messages "
                    "WHERE created_at >= now() - cast(:span AS text)::interval GROUP BY status"
                ),
                {"span": interval},
            )
            counted = {str(status): int(number) for status, number in rows}
            sms[window] = {status: counted.get(status, 0) for status in SMS_STATUSES}
        found["sms"] = sms
        async with AsyncSession(bind=conn) as session:
            present = await partitions.attached(session)
        found["partitions_missing"] = len(partitions.missing(present, partitions.this_month()))
        # last: on a database without migrations (the tests') this fails the transaction
        try:
            found["revision"] = (
                await conn.execute(text("SELECT version_num FROM alembic_version"))
            ).scalar()
        except Exception:
            found["revision"] = None
    return found


async def database_numbers() -> dict[str, Any] | None:
    """None when the database does not answer."""
    try:
        return await asyncio.wait_for(_database_numbers(database.engine), LOOK_SECONDS)
    except Exception:
        return None


async def _ping(url: str, queue: str | None = None) -> tuple[float, int | None]:
    # its own client: the shared one stops trying for a while after failures
    client = Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)
    try:
        began = time.perf_counter()
        await client.ping()
        latency = round((time.perf_counter() - began) * 1000, 1)
        length = int(await client.llen(queue)) if queue else None
        return latency, length
    finally:
        await client.aclose()


async def redis_latency() -> float | None:
    try:
        return (await _ping(get_settings().REDIS_URL))[0]
    except Exception:
        return None


async def celery_queue_length() -> int | None:
    try:
        return (await _ping(get_settings().CELERY_BROKER_URL, CELERY_QUEUE))[1]
    except Exception:
        return None


async def deep_health() -> dict[str, Any]:
    """status "down": the database or Redis does not answer. "degraded": something needs a look."""
    found, redis_ms, waiting = await asyncio.gather(
        database_numbers(), redis_latency(), celery_queue_length()
    )
    head = newest_migration()
    revision = found["revision"] if found else None
    migration = "unknown" if revision is None else "ok" if revision == head else "differs"
    backlog_old = bool(found) and found["oldest_seconds"] > OLD_TASK_SECONDS
    if found is None or redis_ms is None:
        status = "down"
    elif migration != "ok" or backlog_old or waiting is None:
        status = "degraded"
    else:
        status = "ok"
    return {
        "status": status,
        "version": VERSION,
        "checks": {
            "database": {
                "status": "ok" if found else "down",
                "latency_ms": found["latency_ms"] if found else None,
            },
            "redis": {"status": "ok" if redis_ms is not None else "down", "latency_ms": redis_ms},
            "queue": {
                "status": "unknown"
                if found is None or waiting is None
                else "old"
                if backlog_old
                else "ok",
                "deferred_tasks": found["deferred"] if found else None,
                "oldest_deferred_seconds": round(found["oldest_seconds"]) if found else None,
                "waiting_in_queue": waiting,
            },
            "migrations": {"status": migration, "revision": revision, "newest": head},
        },
    }


async def metrics_text() -> str:
    own = metrics.pool_gauges(database.engine.pool)
    samples: dict[str, float] = {}
    if await metrics.flush(own):
        try:
            samples = await metrics.stored()
            for name in (metrics.SLOW_QUERIES, metrics.ORDERS):
                samples.setdefault(name, 0)
            for reason in metrics.LOGIN_REASONS:
                samples.setdefault(metrics.sample(metrics.FAILED_LOGINS, reason=reason), 0)
        except Exception:
            samples = {}
    # Without Redis the totals are left out: a smaller number would look like a restart.
    if not samples:
        process = metrics.process_name()
        samples = {metrics.sample(name, process=process): value for name, value in own.items()}
    found, redis_ms, waiting = await asyncio.gather(
        database_numbers(), redis_latency(), celery_queue_length()
    )
    samples["freya_database_up"] = 1 if found else 0
    samples["freya_redis_up"] = 1 if redis_ms is not None else 0
    if waiting is not None:
        samples["freya_celery_queue_length"] = waiting
    if database.replica is not None:  # only where DATABASE_READ_URL is set
        verdict = await database.replica.look()
        samples["freya_replica_usable"] = int(verdict.usable)
        if verdict.lag_seconds is not None:
            samples["freya_replica_lag_seconds"] = round(verdict.lag_seconds, 3)
    if found:
        samples["freya_database_connections"] = found["connections"]
        samples["freya_database_max_connections"] = found["max_connections"]
        if found["cache_hit_ratio"] is not None:
            samples["freya_database_cache_hit_ratio"] = round(found["cache_hit_ratio"], 4)
        if found["revision"] is not None:
            samples["freya_migration_up_to_date"] = int(found["revision"] == newest_migration())
        samples["freya_deferred_tasks"] = found["deferred"]
        samples["freya_partitions_missing"] = found["partitions_missing"]
        samples["freya_deferred_tasks_oldest_seconds"] = round(found["oldest_seconds"])
        for window, counted in found["sms"].items():
            for status, number in counted.items():
                name = metrics.sample("freya_sms_messages", status=status, window=window)
                samples[name] = number
    return metrics.render(samples)
