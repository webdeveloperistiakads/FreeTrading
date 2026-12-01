"""Safety limits of every database connection, and the few places that get more time.

Phase: D0

Every connection of the API and the workers starts with:
    statement_timeout                    one query may not run longer (30 s)
    idle_in_transaction_session_timeout  a transaction may not sit doing nothing (15 s)
    lock_timeout                         waiting for a row somebody else holds gives up (5 s)

Two named exceptions, both only for the transaction that asks:
    long_job()      the jobs listed in LONG_JOBS may run longer statements
    outside_wait()  work that waits for an outside service (a courier, a payment company, a PDF,
                    file storage) may stay idle longer

Migrations (alembic) connect as the owner and set no limits.
"""

from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings

# The only work that may run statements longer than DB_STATEMENT_TIMEOUT_MS.
LONG_JOBS = frozenset(
    {
        "cart.expire",
        "ledger.daily",
        "maintenance.cleanup",
        "payments.reconcile",
        "payouts.run",
        "pharmacy.daily",
        "reports.export",
        "search.reindex",
        "sellers.refresh_stats",
    }
)
# What PostgreSQL answers when one of the limits stops a query (and a deadlock): try again.
BUSY_SQLSTATES = frozenset(
    {
        "55P03",  # lock_not_available (lock_timeout)
        "57014",  # query_canceled (statement_timeout)
        "25P03",  # idle_in_transaction_session_timeout
        "40P01",  # deadlock_detected
        "40001",  # serialization_failure
    }
)


def server_settings(settings: Settings | None = None) -> dict[str, str]:
    """The `server_settings` of a new connection."""
    s = settings or get_settings()
    return {
        "statement_timeout": str(s.DB_STATEMENT_TIMEOUT_MS),
        "idle_in_transaction_session_timeout": str(s.DB_IDLE_IN_TRANSACTION_TIMEOUT_MS),
        "lock_timeout": str(s.DB_LOCK_TIMEOUT_MS),
    }


def connect_args(settings: Settings | None = None) -> dict[str, Any]:
    """The `connect_args` of every engine of the app.

    DB_PREPARED_STATEMENT_CACHE_SIZE=0 is for a pooler in transaction mode (docs/db-pooling.md):
    no prepared statement is kept, and each gets a name no other client of the same server
    connection can have."""
    s = settings or get_settings()
    size = s.DB_PREPARED_STATEMENT_CACHE_SIZE
    args: dict[str, Any] = {
        "server_settings": server_settings(s),
        "prepared_statement_cache_size": size,
    }
    if size == 0:
        args["statement_cache_size"] = 0
        args["prepared_statement_name_func"] = lambda: f"__freya_{uuid4().hex}__"
    return args


async def _for_this_transaction(session: AsyncSession, name: str, milliseconds: int) -> None:
    # set_config(..., true) is SET LOCAL with the value passed as a parameter
    await session.execute(
        text("SELECT set_config(:name, :value, true)"),
        {"name": name, "value": str(milliseconds)},
    )


async def long_job(session: AsyncSession, name: str) -> None:
    """Give a named job its longer statement time, until this transaction ends."""
    if name not in LONG_JOBS:
        raise ValueError(f"{name!r} is not in LONG_JOBS")
    await _for_this_transaction(
        session, "statement_timeout", get_settings().DB_JOB_STATEMENT_TIMEOUT_MS
    )
    # a read that moves from the replica to the main database asks for this again
    session.info["long_job"] = name


async def outside_wait(session: AsyncSession) -> None:
    """Call before waiting for an outside service inside a transaction."""
    await _for_this_transaction(
        session,
        "idle_in_transaction_session_timeout",
        get_settings().DB_OUTSIDE_WAIT_TIMEOUT_MS,
    )
