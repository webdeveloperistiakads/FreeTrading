"""Monthly partitions: the names and ages, an insert with no month ready, month boundaries,
pruning, the one-row-for-one-id and one-event-once rules, the alert number, and archiving (only a
checked file lets a month be dropped).

Phase: D9
"""

import gzip
import json
import tempfile
import uuid
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import asyncpg
import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core import database, monitoring, partition_archive
from app.core.config import Settings, get_settings
from app.core.partitions import (
    CREATE_FUNCTION,
    TABLES,
    Month,
    attached,
    create_ahead,
    create_month,
    create_partition_sql,
    is_internal_table,
    keep_months,
    missing,
    month_of,
    months,
    name_of,
    this_month,
)
from app.modules.admin.models import AuditLog
from app.modules.notifications.models import SmsMessage
from app.modules.webhooks.models import WebhookEventKey, WebhookInbox
from app.modules.webhooks.repository import WebhooksRepository
from app.workers.celery_app import celery_app
from conftest import _test_url
from scripts.db_partitions import old_copies, restore

LONG_AGO = Month(2001, 1)


# ------------------------------------------------------------------ names and ages
def test_months_are_calendar_months_in_utc() -> None:
    assert Month(2026, 12).plus(1) == Month(2027, 1)
    assert Month(2026, 1).plus(-1) == Month(2025, 12)
    assert Month(2026, 3).plus(-27) == Month(2023, 12)
    # one in the morning in Dhaka on 1 January is still December
    dhaka = datetime.fromisoformat("2027-01-01T01:00:00+06:00")
    assert Month.of(dhaka) == Month(2026, 12)
    assert months(Month(2026, 11), Month(2027, 1)) == [
        Month(2026, 11),
        Month(2026, 12),
        Month(2027, 1),
    ]


def test_partition_names() -> None:
    assert name_of("audit_logs", Month(2027, 3)) == "audit_logs_y2027m03"
    assert month_of("audit_logs_y2027m03") == ("audit_logs", Month(2027, 3))
    assert month_of("audit_logs_default") is None
    for name in ("audit_logs_y2027m03", "sms_messages_default", "audit_logs_unpartitioned"):
        assert is_internal_table(name), name
    for name in ("audit_logs", "orders", "seller_ledger_entries", "users_unpartitioned"):
        assert not is_internal_table(name), name


def test_the_money_ledger_and_stock_are_not_split() -> None:
    assert set(TABLES) == {
        "audit_logs",
        "sms_messages",
        "webhooks_inbox",
        "order_status_events",
        "shipment_events",
    }


def test_how_long_each_table_is_kept() -> None:
    settings = Settings(_env_file=None)
    assert [keep_months(t, settings) for t in TABLES] == [24, 12, 6, 36, 36]
    now = Month(2026, 12)
    # six whole months before December are June to November
    assert not partition_archive.is_old(Month(2026, 6), now, 6)
    assert partition_archive.is_old(Month(2026, 5), now, 6)
    assert not partition_archive.is_old(now, now, 1)
    assert not partition_archive.is_old(Month(2027, 2), now, 6)


def test_missing_months_are_named() -> None:
    now = Month(2026, 12)
    present = {name_of(t, m) for t in TABLES for m in months(now, now.plus(3))}
    assert missing(present, now) == []
    present.remove("sms_messages_y2027m02")
    assert missing(present, now) == ["sms_messages_y2027m02"]
    assert len(missing(set(), now)) == len(TABLES) * 4


def test_the_timed_job_is_on_the_schedule() -> None:
    assert celery_app.conf.beat_schedule["partitions"]["task"] == "maintenance.partitions"
    celery_app.loader.import_default_modules()
    assert "maintenance.partitions" in celery_app.tasks


# ------------------------------------------------------------------ in the database
@pytest_asyncio.fixture(loop_scope="session")
async def split(db_session: AsyncSession) -> AsyncSession:
    """The test database has the default partitions only; the function comes with a migration.
    Everything made in this session is rolled back."""
    connection = await db_session.connection()
    await connection.exec_driver_sql(CREATE_FUNCTION)
    return db_session


async def partition_of(session: AsyncSession, table: str, row: uuid.UUID) -> str:
    found = await session.execute(
        text(f"SELECT tableoid::regclass::text FROM {table} WHERE id = :id"),  # noqa: S608
        {"id": row},
    )
    return str(found.scalar_one())


def log(created_at: datetime | None = None) -> AuditLog:
    row = AuditLog(action="probe", entity_type="probe")
    if created_at:
        row.created_at = created_at
    return row


async def test_an_insert_never_waits_for_its_month_and_the_row_moves_later(
    split: AsyncSession,
) -> None:
    now = this_month()
    row = log()
    split.add(row)
    await split.flush()
    assert await partition_of(split, "audit_logs", row.id) == "audit_logs_default"
    would, _ = await create_ahead(split, dry_run=True)
    assert len(would) == len(TABLES) * 4 and await attached(split) == {
        f"{t}_default" for t in TABLES
    }
    made, failed = await create_ahead(split)
    assert failed == [] and sorted(made) == sorted(would)
    assert missing(await attached(split), now) == []
    assert await partition_of(split, "audit_logs", row.id) == name_of("audit_logs", now)
    assert await create_ahead(split) == ([], [])
    # still found by its id alone
    assert await split.get(AuditLog, row.id) is row


async def test_rows_go_to_the_month_they_were_made_in(split: AsyncSession) -> None:
    first = this_month().plus(1)
    for month in (first, first.plus(1)):
        await create_month(split, "audit_logs", month)
    edge = datetime(first.plus(1).year, first.plus(1).month, 1, tzinfo=UTC)
    before = log(datetime.fromtimestamp(edge.timestamp() - 0.000001, UTC))
    after = log(edge)
    split.add_all([before, after])
    await split.flush()
    assert await partition_of(split, "audit_logs", before.id) == name_of("audit_logs", first)
    assert await partition_of(split, "audit_logs", after.id) == name_of("audit_logs", first.plus(1))


async def test_a_question_about_recent_rows_skips_the_old_months(split: AsyncSession) -> None:
    now = this_month()
    connection = await split.connection()
    for month in (LONG_AGO, LONG_AGO.plus(1)):
        await connection.exec_driver_sql(create_partition_sql("audit_logs", month))
    await create_month(split, "audit_logs", now)
    plan = await connection.exec_driver_sql(
        "EXPLAIN SELECT * FROM audit_logs WHERE created_at >= "  # noqa: S608
        f"'{now.start}' ORDER BY created_at DESC LIMIT 20"
    )
    text_ = "\n".join(row[0] for row in plan)
    assert name_of("audit_logs", now) in text_
    assert name_of("audit_logs", LONG_AGO) not in text_


@pytest.mark.parametrize(
    ("table", "month"),
    [
        ("users", this_month()),
        ("seller_ledger_entries", this_month()),
        ("audit_logs", this_month().plus(13)),
        ("audit_logs", this_month().plus(-13)),
    ],
)
async def test_the_function_makes_nothing_else(
    split: AsyncSession, table: str, month: Month
) -> None:
    with pytest.raises(DBAPIError):
        async with split.begin_nested():
            await create_month(split, table, month)


def sms(row_id: uuid.UUID) -> SmsMessage:
    return SmsMessage(
        id=row_id, to_phone="+8801700000000", template="otp", parts=1, provider="fake"
    )


async def test_one_text_has_one_row_even_across_months(db_session: AsyncSession) -> None:
    row_id = uuid.uuid4()
    db_session.add(sms(row_id))
    await db_session.flush()
    again = sms(row_id)
    again.created_at = datetime(2001, 1, 5, tzinfo=UTC)
    with pytest.raises(IntegrityError, match="uq_sms_messages_id"):
        async with db_session.begin_nested():
            await db_session.execute(
                text(
                    "INSERT INTO sms_messages (id, to_phone, template, parts, provider, "
                    "created_at) VALUES (:id, '+8801700000001', 'otp', 1, 'fake', :at)"
                ),
                {"id": row_id, "at": again.created_at},
            )


async def test_one_webhook_event_is_stored_once(db_session: AsyncSession) -> None:
    repo = WebhooksRepository(db_session)
    event = {"provider": "pathao", "headers": {}, "body": "{}", "signature_ok": True}
    first = await repo.add_if_new(event_id="evt-1", **event)
    assert first is not None and first.status == "received" and first.created_at
    assert await repo.add_if_new(event_id="evt-1", **event) is None
    other = await repo.add_if_new(event_id="evt-1", **{**event, "provider": "redx"})
    assert other is not None
    # the database itself refuses it, whoever writes, in whatever month
    with pytest.raises(IntegrityError, match="uq_webhook_event_keys_provider_event"):
        async with db_session.begin_nested():
            db_session.add(
                WebhookInbox(event_id="evt-1", created_at=datetime(2001, 1, 1, tzinfo=UTC), **event)
            )
            await db_session.flush()
    kept = await db_session.scalars(
        select(WebhookEventKey).where(WebhookEventKey.event_id == "evt-1")
    )
    assert len(kept.all()) == 2


async def test_the_metrics_count_the_missing_months(
    db_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(database, "engine", db_engine)
    found = await monitoring.database_numbers()
    assert found is not None and found["partitions_missing"] == len(TABLES) * 4
    page = await monitoring.metrics_text()
    assert f"freya_partitions_missing {len(TABLES) * 4}" in page


# ------------------------------------------------------------------ archiving (committed work)
@pytest.fixture
def folder() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as made:
        yield Path(made)


def written(folder: Path) -> list[Path]:
    return list(folder.iterdir())


def read_manifest(path: Path) -> tuple[dict[str, Any], Path]:
    manifest = json.loads(path.read_text())
    return manifest, path.parent / manifest["file"]


def owner_url() -> str:
    url = make_url(_test_url()).set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


OLD_PARTS = ("audit_logs", "webhooks_inbox")


@pytest_asyncio.fixture(loop_scope="session")
async def old_month(db_engine: AsyncEngine) -> AsyncIterator[asyncpg.Connection]:
    """A month of 2001 with three audit rows (awkward text among them), really committed."""
    conn = await asyncpg.connect(owner_url())

    async def clean() -> None:
        for table in OLD_PARTS:
            name = name_of(table, LONG_AGO)
            await conn.execute(f"DROP TABLE IF EXISTS {name}, restored_{name}")
        await conn.execute("DROP TABLE IF EXISTS audit_logs_unpartitioned")
        await conn.execute("DELETE FROM webhook_event_keys WHERE event_id LIKE 'archive-%'")

    await clean()
    await conn.execute(create_partition_sql("audit_logs", LONG_AGO))
    for note in ("plain", 'comma, "quote"\nnew line', ""):
        await conn.execute(
            "INSERT INTO audit_logs (id, action, entity_type, user_agent, after, created_at) "
            "VALUES (gen_random_uuid(), 'old', 'probe', $1, $2::text::jsonb, "
            "'2001-01-10 10:00+00')",
            note,
            json.dumps({"note": note}),
        )
    await conn.execute(
        "INSERT INTO audit_logs (id, action, entity_type, created_at) "
        "VALUES (gen_random_uuid(), 'old', 'nulls', '2001-01-11+00')"
    )
    try:
        yield conn
    finally:
        await clean()
        await conn.close()


async def exists(conn: asyncpg.Connection, name: str) -> bool:
    return bool(await conn.fetchval("SELECT to_regclass('public.' || $1) IS NOT NULL", name))


async def rows(conn: asyncpg.Connection, table: str) -> list[Any]:
    return [
        tuple(r)
        for r in await conn.fetch(
            f"SELECT * FROM {table} WHERE entity_type IN ('probe', 'nulls') ORDER BY id"  # noqa: S608
        )
    ]


async def test_a_dry_run_changes_nothing(old_month: asyncpg.Connection, folder: Path) -> None:
    found = await partition_archive.archive(owner_url(), dry_run=True, folder=folder)
    assert found == [{"partition": "audit_logs_y2001m01", "rows": 4, "would": "archive and drop"}]
    assert written(folder) == []
    assert "audit_logs_y2001m01" in {
        r["relname"]
        for r in await old_month.fetch("SELECT relname FROM pg_class WHERE relispartition")
    }


async def test_an_old_month_is_written_checked_and_dropped_and_can_be_read_back(
    old_month: asyncpg.Connection, folder: Path
) -> None:
    before = await rows(old_month, "audit_logs")
    found = await partition_archive.archive(owner_url(), folder=folder)
    assert [item["rows"] for item in found] == [4], found
    assert not await exists(old_month, "audit_logs_y2001m01")
    path = Path(found[0]["manifest"])
    manifest, data = read_manifest(path)
    assert manifest["rows"] == 4 and data.stat().st_size == manifest["bytes"]
    assert data.with_name(data.name + ".sha256").read_text().startswith(manifest["sha256"])
    assert "4 rows are in restored_audit_logs_y2001m01" in await restore(old_month, path)
    assert await rows(old_month, "restored_audit_logs_y2001m01") == before


@pytest.mark.parametrize("damage", ["truncated", "one row less", "one row changed"])
async def test_a_file_that_does_not_check_out_drops_nothing(
    old_month: asyncpg.Connection,
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    damage: str,
) -> None:
    real = partition_archive.dump

    async def broken(conn: asyncpg.Connection, old: Any, where: Path) -> Path:
        path = await real(conn, old, where)
        manifest = json.loads(path.read_text())
        data = path.parent / manifest["file"]
        content = gzip.decompress(data.read_bytes())
        if damage == "truncated":
            data.write_bytes(data.read_bytes()[:-12])
        elif damage == "one row less":
            data.write_bytes(gzip.compress(content[: content.rstrip(b"\n").rfind(b"\n") + 1]))
        else:
            data.write_bytes(gzip.compress(content.replace(b"plain", b"plane")))
        # the checksum matches the damaged file: the rows themselves must give it away
        if damage != "truncated":
            manifest["sha256"] = partition_archive._sha256(data)
            path.write_text(json.dumps(manifest))
        return path

    monkeypatch.setattr(partition_archive, "dump", broken)
    found = await partition_archive.archive(owner_url(), folder=folder)
    assert "failed" in found[0], found
    # detached, whole, and taken up again by the next run
    assert await old_month.fetchval("SELECT count(*) FROM audit_logs_y2001m01") == 4
    monkeypatch.setattr(partition_archive, "dump", real)
    again = await partition_archive.archive(owner_url(), folder=folder)
    assert [item["rows"] for item in again] == [4], again
    assert not await exists(old_month, "audit_logs_y2001m01")


async def test_unprocessed_messages_and_unchecked_copies_are_left_alone(
    old_month: asyncpg.Connection, folder: Path
) -> None:
    await old_month.execute(create_partition_sql("webhooks_inbox", LONG_AGO))
    await old_month.execute(
        "INSERT INTO webhooks_inbox (id, provider, event_id, headers, body, signature_ok, "
        "created_at) VALUES (gen_random_uuid(), 'redx', 'archive-1', '{}', 'x', true, "
        "'2001-01-02+00')"
    )
    await old_month.execute("CREATE TABLE audit_logs_unpartitioned (LIKE audit_logs)")
    found = await partition_archive.archive(owner_url(), folder=folder)
    reasons = {item["partition"]: item["skipped"] for item in found}
    assert "never processed" in reasons["webhooks_inbox_y2001m01"]
    assert "check and drop audit_logs_unpartitioned" in reasons["audit_logs_y2001m01"]
    assert written(folder) == []
    # a kept copy with a row the table does not have is not dropped
    await old_month.execute(
        "INSERT INTO audit_logs_unpartitioned SELECT * FROM audit_logs_y2001m01 LIMIT 1"
    )
    await old_month.execute("UPDATE audit_logs_unpartitioned SET id = gen_random_uuid()")
    lines, good = await old_copies(old_month, drop=True)
    assert not good and "1 of them not in audit_logs" in lines[0]
    assert await exists(old_month, "audit_logs_unpartitioned")
    await old_month.execute("DELETE FROM audit_logs_unpartitioned")
    lines, good = await old_copies(old_month, drop=True)
    assert good and lines[0].endswith("dropped")


def test_the_settings_are_in_the_example_file() -> None:
    example = (Path(__file__).parent.parent / ".env.example").read_text(encoding="utf-8")
    for setting in {*TABLES.values(), "PARTITION_ARCHIVE_DIR", "PARTITION_AUTO_ARCHIVE"}:
        assert f"{setting}=" in example
    assert get_settings().PARTITION_AUTO_ARCHIVE is False
