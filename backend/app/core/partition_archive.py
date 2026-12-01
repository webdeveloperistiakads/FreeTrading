"""Archive old months: detach, write to a compressed file, check the file, only then drop.

Phase: D9

For each month older than its table keeps:

1. detach the partition (the table no longer shows its rows; they are untouched);
2. write it to <folder>/<table>/<partition>_<time>.csv.gz, with a .sha256 and a .json manifest;
3. check the file: its checksum, then load it into a temporary table and compare every row with
   the detached partition, in both directions;
4. drop the partition. Not before.

A step that fails leaves the detached partition in the database, and the next run takes it up
again. Needs the owner of the tables (DATABASE_MIGRATE_URL).
"""

import asyncio
import gzip
import hashlib
import json
import logging
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import asyncpg

from app.core.config import Settings, get_settings
from app.core.partitions import OLD_SUFFIX, Month, keep_months, month_of, this_month

logger = logging.getLogger("freya.partitions")

# every monthly partition of the schema, attached or already detached
CANDIDATES = """
    SELECT c.relname AS name, c.relispartition AS attached
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY 1"""


class ArchiveError(RuntimeError):
    pass


@dataclass(frozen=True)
class Old:
    table: str
    name: str
    month: Month
    attached: bool


def archive_dir(settings: Settings | None = None) -> Path:
    given = (settings or get_settings()).PARTITION_ARCHIVE_DIR
    if given:
        return Path(given)
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "freya-archive"


def is_old(month: Month, now: Month, keep: int) -> bool:
    """Every row of this month is from before the `keep` whole months that come before this one."""
    return month < now.plus(-keep)


async def old_partitions(
    conn: asyncpg.Connection, settings: Settings, now: Month | None = None
) -> list[Old]:
    now = now or this_month()
    found = []
    for row in await conn.fetch(CANDIDATES):
        parsed = month_of(row["name"])
        if parsed and is_old(parsed[1], now, keep_months(parsed[0], settings)):
            found.append(Old(parsed[0], row["name"], parsed[1], row["attached"]))
    return found


async def why_not(conn: asyncpg.Connection, old: Old) -> str:
    """A reason to leave this month where it is, or an empty text."""
    if await conn.fetchval("SELECT to_regclass('public.' || $1)::text", old.table + OLD_SUFFIX):
        return f"check and drop {old.table}{OLD_SUFFIX} first (scripts.db_partitions old)"
    if old.table == "webhooks_inbox" and await conn.fetchval(
        f"SELECT EXISTS (SELECT 1 FROM {old.name} WHERE status = 'received' AND signature_ok)"  # noqa: S608
    ):
        return "it holds messages that were never processed"
    return ""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


async def dump(conn: asyncpg.Connection, old: Old, folder: Path) -> Path:
    """Write the detached partition to a new file. Returns the manifest's path."""
    place = folder / old.table
    await asyncio.to_thread(place.mkdir, parents=True, exist_ok=True)
    stem = f"{old.name}_{datetime.now(UTC):%Y%m%dT%H%M%S%f}Z"
    data = place / f"{stem}.csv.gz"
    part = place / f"{stem}.csv.gz.part"
    columns = [
        r["attname"]
        for r in await conn.fetch(
            "SELECT attname FROM pg_attribute WHERE attrelid = $1::text::regclass "
            "AND attnum > 0 AND NOT attisdropped ORDER BY attnum",
            old.name,
        )
    ]
    async with conn.transaction(isolation="repeatable_read", readonly=True):
        rows = await conn.fetchval(f"SELECT count(*) FROM {old.name}", timeout=3600)  # noqa: S608
        with gzip.open(part, "wb") as file:
            await conn.copy_from_table(
                old.name, schema_name="public", output=file, format="csv", header=True,
                columns=columns, timeout=3600,
            )  # fmt: skip
    part.replace(data)
    digest = _sha256(data)
    data.with_name(data.name + ".sha256").write_text(f"{digest}  {data.name}\n", encoding="ascii")
    manifest = {
        "table": old.table,
        "partition": old.name,
        "from": old.month.start,
        "to": old.month.plus(1).start,
        "file": data.name,
        "rows": rows,
        "columns": columns,
        "bytes": data.stat().st_size,
        "sha256": digest,
        "archived_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    path = place / f"{stem}.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return path


async def load(conn: asyncpg.Connection, manifest: dict[str, Any], data: Path, table: str) -> None:
    """Copy an archive file into an existing table of the same columns."""
    with gzip.open(data, "rb") as file:
        await conn.copy_to_table(
            table, source=file, format="csv", header=True, columns=manifest["columns"],
            timeout=3600,
        )  # fmt: skip


async def verify(conn: asyncpg.Connection, manifest_path: Path, table: str) -> int:
    """Check the file against `table`. Returns the number of rows; raises ArchiveError."""
    manifest = json.loads(await asyncio.to_thread(manifest_path.read_text, "utf-8"))
    data = manifest_path.parent / manifest["file"]
    if _sha256(data) != manifest["sha256"]:
        raise ArchiveError(f"{data.name}: the checksum does not match")
    async with conn.transaction():
        await conn.execute(f"CREATE TEMPORARY TABLE archive_check (LIKE {table}) ON COMMIT DROP")
        try:
            await load(conn, manifest, data, "archive_check")
        except (asyncpg.PostgresError, OSError, EOFError) as exc:
            raise ArchiveError(f"{data.name} cannot be read back: {type(exc).__name__}") from exc
        rows = await conn.fetchval("SELECT count(*) FROM archive_check", timeout=3600)
        different = 0
        for left, right in ((table, "archive_check"), ("archive_check", table)):
            different += await conn.fetchval(
                f"SELECT count(*) FROM (SELECT * FROM {left} "  # noqa: S608
                f"EXCEPT ALL SELECT * FROM {right}) d",
                timeout=3600,
            )
    if rows != manifest["rows"] or different:
        raise ArchiveError(
            f"{data.name}: {rows} rows read back ({manifest['rows']} written), "
            f"{different} rows differ"
        )
    return int(rows)


async def archive_one(conn: asyncpg.Connection, old: Old, folder: Path) -> dict[str, Any]:
    if old.attached:
        async with conn.transaction():
            await conn.execute("SET LOCAL lock_timeout = '5s'")
            await conn.execute(f"ALTER TABLE {old.table} DETACH PARTITION {old.name}")
    manifest = await dump(conn, old, folder)
    rows = await verify(conn, manifest, old.name)
    await conn.execute(f"DROP TABLE {old.name}")
    logger.info("partition archived", extra={"partition": old.name, "rows": rows})
    return {"partition": old.name, "rows": rows, "manifest": str(manifest)}


async def archive(
    url: str,
    *,
    dry_run: bool = False,
    folder: Path | None = None,
    settings: Settings | None = None,
    now: Month | None = None,
) -> list[dict[str, Any]]:
    """Archive every month that is too old. One that fails does not stop the others."""
    settings = settings or get_settings()
    folder = folder or archive_dir(settings)
    conn = await asyncpg.connect(url.replace("+asyncpg", ""))
    done: list[dict[str, Any]] = []
    try:
        for old in await old_partitions(conn, settings, now):
            reason = await why_not(conn, old)
            if reason:
                done.append({"partition": old.name, "skipped": reason})
                continue
            if dry_run:
                rows = await conn.fetchval(f"SELECT count(*) FROM {old.name}", timeout=600)  # noqa: S608
                done.append({"partition": old.name, "rows": rows, "would": "archive and drop"})
                continue
            try:
                done.append(await archive_one(conn, old, folder))
            except (asyncpg.PostgresError, ArchiveError, OSError) as exc:
                logger.error(
                    "partition not archived",
                    extra={"partition": old.name, "error": type(exc).__name__},
                )
                done.append({"partition": old.name, "failed": str(exc)})
    finally:
        await conn.close()
    return done
