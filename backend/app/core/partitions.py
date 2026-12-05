"""Monthly partitions of the log-like tables (docs/db-partitioning.md).

Phase: D9

A partitioned table is split by `created_at`, one partition per calendar month in UTC
("audit_logs_y2026m12"), plus a default partition that takes any row no month claims, so an insert
never fails because a partition is missing. The next MONTHS_AHEAD months are made ahead of time by
a timed job, through a database function that may do only that: the application cannot change
tables otherwise. Old months are archived by app/core/partition_archive.py.

The SQL below is also run by the migrations. Changing it needs a new migration.
"""

import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import DDL, DateTime, Table, event, func, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.core.config import Settings

logger = logging.getLogger("freya.partitions")

KEY = "created_at"
MONTHS_AHEAD = 3
BY_RANGE: dict[str, Any] = {"postgresql_partition_by": f"RANGE ({KEY})"}
# table -> the setting that says how many whole months before the current one are kept
TABLES: dict[str, str] = {
    "audit_logs": "PARTITION_KEEP_MONTHS_AUDIT_LOGS",
    "sms_messages": "PARTITION_KEEP_MONTHS_SMS",
    "webhooks_inbox": "PARTITION_KEEP_MONTHS_WEBHOOKS",
    "order_status_events": "PARTITION_KEEP_MONTHS_EVENTS",
    "shipment_events": "PARTITION_KEEP_MONTHS_EVENTS",
}
# the table a foreign key of a partitioned table points at
REFERENCES = {"order_status_events": "seller_orders", "shipment_events": "shipments"}
OLD_SUFFIX = "_unpartitioned"  # the table kept by a migration until it has been checked
_PARTITION = re.compile(rf"^({'|'.join(TABLES)})_(?:default|y(\d{{4}})m(\d{{2}}))$")


class MonthlyPartitioned:
    """For a model whose table is split by month. PostgreSQL wants the partition column in the
    primary key, so the table's key is (id, created_at). The model is still found by `id` alone:
    it is a random UUID. Give the table PrimaryKeyConstraint("id", "created_at") and BY_RANGE."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True, server_default=func.now(), nullable=False
    )

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:  # noqa: N805
        return {"primary_key": [cls.__table__.c.id]}  # type: ignore[attr-defined]


@dataclass(frozen=True, order=True)
class Month:
    year: int
    month: int

    @classmethod
    def of(cls, moment: date | datetime) -> "Month":
        if isinstance(moment, datetime) and moment.tzinfo is not None:
            moment = moment.astimezone(UTC)
        return cls(moment.year, moment.month)

    def plus(self, months: int) -> "Month":
        years, index = divmod(self.year * 12 + self.month - 1 + months, 12)
        return Month(years, index + 1)

    @property
    def first_day(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def start(self) -> str:
        return f"{self.year:04d}-{self.month:02d}-01 00:00:00+00"


def this_month() -> Month:
    return Month.of(datetime.now(UTC))


def months(first: Month, last: Month) -> list[Month]:
    found = []
    while first <= last:
        found.append(first)
        first = first.plus(1)
    return found


def name_of(table: str, month: Month) -> str:
    return f"{table}_y{month.year:04d}m{month.month:02d}"


def month_of(name: str) -> tuple[str, Month] | None:
    """("audit_logs", month) for the name of a monthly partition, else None."""
    match = _PARTITION.match(name)
    if not match or match.group(2) is None:
        return None
    return match.group(1), Month(int(match.group(2)), int(match.group(3)))


def is_internal_table(name: str) -> bool:
    """A table that no model describes: a partition, or the copy a migration kept."""
    if name.endswith(OLD_SUFFIX):
        return name.removesuffix(OLD_SUFFIX) in TABLES
    return _PARTITION.match(name) is not None


def keep_months(table: str, settings: Settings) -> int:
    return int(getattr(settings, TABLES[table]))


def create_partition_sql(table: str, month: Month, parent: str = "") -> str:
    """A new, empty month of a table (used by the migrations, before the table is in use)."""
    return (
        f"CREATE TABLE {name_of(table, month)} PARTITION OF {parent or table} "
        f"FOR VALUES FROM ('{month.start}') TO ('{month.plus(1).start}')"
    )


_NAMES = ", ".join(f"'{table}'" for table in TABLES)
_REFERENCED = " ".join(f"WHEN '{table}' THEN '{other}'" for table, other in REFERENCES.items())

# Runs with the rights of the owner of the tables (SECURITY DEFINER), so that the application's
# role can have a month made without being able to change tables in any other way. Rows that
# waited in the default partition are moved into the new month.
CREATE_FUNCTION = f"""
CREATE OR REPLACE FUNCTION freya_create_partition(parent text, wanted date) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
SET lock_timeout = '3s' AS $$
DECLARE
    first date := date_trunc('month', wanted)::date;
    present date := date_trunc('month', now() AT TIME ZONE 'UTC')::date;
    child text := parent || '_y' || to_char(date_trunc('month', wanted), 'YYYY"m"MM');
    fallback text := parent || '_default';
    referenced text := CASE parent {_REFERENCED} END;
    lower_bound timestamptz;
    upper_bound timestamptz;
BEGIN
    IF parent IS NULL OR parent NOT IN ({_NAMES}) THEN
        RAISE EXCEPTION 'not a table with monthly partitions: %', parent;
    END IF;
    IF first IS NULL OR first < present - interval '12 months'
       OR first > present + interval '12 months' THEN
        RAISE EXCEPTION 'only months within a year of today: %', wanted;
    END IF;
    -- one at a time
    PERFORM pg_advisory_xact_lock(hashtext('freya_create_partition'));
    IF to_regclass('public.' || quote_ident(child)) IS NOT NULL THEN
        RETURN false;
    END IF;
    lower_bound := first::timestamp AT TIME ZONE 'UTC';
    upper_bound := (first + interval '1 month') AT TIME ZONE 'UTC';
    -- the referenced table first: a writer that holds it may still be waiting for the default
    -- partition, and the other order could deadlock with it
    IF referenced IS NOT NULL THEN
        EXECUTE format('LOCK TABLE public.%I IN SHARE ROW EXCLUSIVE MODE', referenced);
    END IF;
    EXECUTE format('LOCK TABLE public.%I IN ACCESS EXCLUSIVE MODE', fallback);
    EXECUTE format(
        'CREATE TABLE public.%I (LIKE public.%I INCLUDING DEFAULTS INCLUDING CONSTRAINTS)',
        child, parent);
    EXECUTE format(
        'WITH moved AS (DELETE FROM public.%I WHERE created_at >= %L AND created_at < %L '
        'RETURNING *) INSERT INTO public.%I SELECT * FROM moved',
        fallback, lower_bound, upper_bound, child);
    EXECUTE format(
        'ALTER TABLE public.%I ATTACH PARTITION public.%I FOR VALUES FROM (%L) TO (%L)',
        parent, child, lower_bound, upper_bound);
    RETURN true;
END $$
"""  # noqa: S608  (built from the constant table names above)
REVOKE_FUNCTION = "REVOKE ALL ON FUNCTION freya_create_partition(text, date) FROM PUBLIC"

# A text's row is named by its task's id, and a task that runs twice must not send twice. The key
# (id, created_at) no longer says that by itself. The lock is one of 64, so that a large load does
# not fill the lock table.
SMS_ONCE_FUNCTION = """
CREATE OR REPLACE FUNCTION freya_sms_id_once() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtext('sms_messages'), abs(hashtext(NEW.id::text) % 64));
    IF EXISTS (SELECT 1 FROM sms_messages WHERE id = NEW.id) THEN
        RAISE unique_violation USING MESSAGE = 'duplicate sms id (uq_sms_messages_id)',
            CONSTRAINT = 'uq_sms_messages_id';
    END IF;
    RETURN NEW;
END $$
"""
SMS_ONCE_TRIGGER = (
    "CREATE TRIGGER sms_id_once BEFORE INSERT ON sms_messages "
    "FOR EACH ROW EXECUTE FUNCTION freya_sms_id_once()"
)
# One webhook for each (provider, event_id): a unique index of the partitioned table would have to
# hold created_at and would let a repeat in. The pair is claimed in a table that is not split.
WEBHOOK_ONCE_FUNCTION = """
CREATE OR REPLACE FUNCTION freya_claim_webhook_event() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO webhook_event_keys (id, provider, event_id)
    VALUES (gen_random_uuid(), NEW.provider, NEW.event_id);
    RETURN NEW;
END $$
"""
WEBHOOK_ONCE_TRIGGER = (
    "CREATE TRIGGER webhook_event_once BEFORE INSERT ON webhooks_inbox "
    "FOR EACH ROW EXECUTE FUNCTION freya_claim_webhook_event()"
)
TRIGGERS = {
    "sms_messages": (SMS_ONCE_FUNCTION, SMS_ONCE_TRIGGER),
    "webhooks_inbox": (WEBHOOK_ONCE_FUNCTION, WEBHOOK_ONCE_TRIGGER),
}


def prepare_new_table(table: Table) -> None:
    """For databases built from the models (the tests): the default partition and the triggers.
    The migrations do the same and add the months."""
    statements = [f"CREATE TABLE {table.name}_default PARTITION OF {table.name} DEFAULT"]
    statements += TRIGGERS.get(table.name, ())
    for statement in statements:
        # DDL() reads a percent sign as its own
        event.listen(table, "after_create", DDL(statement.replace("%", "%%")))  # type: ignore[no-untyped-call]


async def attached(session: AsyncSession, tables: Iterable[str] = TABLES) -> set[str]:
    """The names of the partitions that belong to these tables now."""
    rows = await session.execute(
        text(
            "SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid "
            "JOIN pg_class p ON p.oid = i.inhparent "
            "JOIN pg_namespace n ON n.oid = p.relnamespace "
            "WHERE n.nspname = 'public' AND p.relname = ANY (:tables)"
        ),
        {"tables": list(tables)},
    )
    return {str(name) for (name,) in rows}


def missing(present: set[str], now: Month, ahead: int = MONTHS_AHEAD) -> list[str]:
    """Partitions of this month and the next ones that do not exist."""
    wanted = (name_of(t, m) for t in TABLES for m in months(now, now.plus(ahead)))
    return [name for name in wanted if name not in present]


async def months_waiting_in_default(session: AsyncSession, table: str) -> list[Month]:
    """Months that have rows in the default partition."""
    rows = await session.execute(
        text(
            "SELECT DISTINCT date_trunc('month', created_at AT TIME ZONE 'UTC') "  # noqa: S608
            f"FROM {table}_default"
        )
    )
    return sorted(Month.of(moment) for (moment,) in rows)


async def create_month(session: AsyncSession, table: str, month: Month) -> bool:
    """True when it was made now, False when it was there. Commit to keep it."""
    made = await session.execute(
        text("SELECT freya_create_partition(:table, :month)"),
        {"table": table, "month": month.first_day},
    )
    return bool(made.scalar_one())


async def create_ahead(
    session: AsyncSession, *, dry_run: bool = False
) -> tuple[list[str], list[str]]:
    """Make this month, the next MONTHS_AHEAD and any month with rows waiting in a default
    partition. Each is committed on its own, so one that cannot be made now (a busy table) does
    not hold back the others. Returns (made, failed)."""
    present = await attached(session)
    now = this_month()
    made: list[str] = []
    failed: list[str] = []
    for table in TABLES:
        wanted = set(months(now, now.plus(MONTHS_AHEAD)))
        wanted |= {
            m
            for m in await months_waiting_in_default(session, table)
            if now.plus(-12) <= m <= now.plus(12)
        }
        for month in sorted(wanted):
            name = name_of(table, month)
            if name in present:
                continue
            if dry_run:
                made.append(name)
                continue
            try:
                if await create_month(session, table, month):
                    made.append(name)
                await session.commit()
            except DBAPIError as exc:
                await session.rollback()
                logger.error(
                    "partition not created",
                    extra={"partition": name, "error": type(exc.orig).__name__},
                )
                failed.append(name)
    return made, failed
