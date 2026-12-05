"""A full logical backup of one database: pg_dump custom format, a checksum and a manifest.

    uv run python -m scripts.db_backup                       # the database of .env
    uv run python -m scripts.db_backup --database freya_scale
    uv run python -m scripts.db_backup --no-prune            # keep every older backup

Files in BACKUP_DIR (default %LOCALAPPDATA%\\freya-backups, else ~/freya-backups):

    <database>_<UTC time>.dump              pg_dump -Fc
    <database>_<UTC time>.dump.sha256       its checksum (sha256sum format)
    <database>_<UTC time>.manifest.json     size, rows of every table, money sums, migration

The manifest and the dump see the same moment (one exported snapshot), so a restore can be compared
row for row (scripts/db_restore_drill.py). The manifest is written last: a dump without one is not a
backup. Afterwards old backups of the same database are removed: the newest of each of the last
BACKUP_KEEP_DAILY days, BACKUP_KEEP_WEEKLY weeks and BACKUP_KEEP_MONTHLY months stay.

It connects with BACKUP_DATABASE_URL, else DATABASE_MIGRATE_URL, else DATABASE_URL. The password
goes to pg_dump in its environment: it is never on a command line and never printed.
A backup holds phone numbers and addresses: keep the folder private.

Phase: D4
"""

import argparse
import asyncio
import hashlib
import json
import os
import re
import subprocess  # nosec B404
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import asyncpg
from sqlalchemy.engine import URL, make_url

from app.core.config import get_settings
from scripts import local_pg

STAMP = "%Y%m%dT%H%M%SZ"
MANIFEST = ".manifest.json"
# every table a person made, a partitioned table once (its partitions are counted through it)
TABLES = """
    SELECT n.nspname AS schema, c.relname AS name
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition
      AND n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema'
    ORDER BY 1, 2"""
MONEY = {
    "ledger_poisha": "SELECT coalesce(sum(amount_poisha), 0)::bigint FROM seller_ledger_entries",
    "payouts_poisha": "SELECT coalesce(sum(amount_poisha), 0)::bigint FROM payouts",
    "payouts_paid_poisha": (
        "SELECT coalesce(sum(amount_poisha), 0)::bigint FROM payouts WHERE status = 'paid'"
    ),
}


def backup_dir(given: str = "") -> Path:
    chosen = given or get_settings().BACKUP_DIR
    if chosen:
        return Path(chosen)
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "freya-backups"


def source_url(url: str = "", database: str = "") -> URL:
    s = get_settings()
    chosen = url or s.BACKUP_DATABASE_URL or s.DATABASE_MIGRATE_URL or s.DATABASE_URL
    parsed = make_url(chosen).set(drivername="postgresql")
    return parsed.set(database=database) if database else parsed


def plain(url: URL) -> str:
    return url.render_as_string(hide_password=False)


def pg_command(program: str, url: URL, *args: str) -> None:
    """Run pg_dump or pg_restore against `url`. The password is passed in the environment."""
    where = ["-h", url.host or "localhost", "-p", str(url.port or 5432)]
    if url.username:
        where += ["-U", url.username]
    environment = {**os.environ, "PGPASSWORD": url.password or ""}
    # fixed program names and our own arguments, no shell
    done = subprocess.run(  # noqa: S603  # nosec B603
        [local_pg.tool(program), *where, "--no-password", *args],
        check=False,
        capture_output=True,
        env=environment,
    )
    if done.returncode:
        raise RuntimeError(f"{program} failed: {done.stderr.decode(errors='replace')[-2000:]}")


def checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


async def facts(conn: asyncpg.Connection) -> dict[str, Any]:
    """What a restored copy must show again: rows of every table, money sums, migration."""
    tables: dict[str, int] = {}
    for row in await conn.fetch(TABLES):
        name = row["name"] if row["schema"] == "public" else f"{row['schema']}.{row['name']}"
        counted = f"SELECT count(*) FROM {_quoted(row['schema'])}.{_quoted(row['name'])}"  # noqa: S608
        tables[name] = await conn.fetchval(counted, timeout=600)
    money = {
        key: await conn.fetchval(sql, timeout=600)
        for key, sql in MONEY.items()
        if sql.split(" FROM ")[1].split()[0] in tables
    }
    revision = None
    if "alembic_version" in tables:
        revision = await conn.fetchval("SELECT version_num FROM alembic_version")
    return {"tables": tables, "money": money, "revision": revision}


def keep(taken: list[datetime], daily: int, weekly: int, monthly: int) -> set[datetime]:
    """Which backups stay: the newest of each of the last `daily` days that have one, the same for
    weeks and months. The newest backup always stays."""
    newest_first = sorted(taken, reverse=True)
    kept = set(newest_first[:1])
    periods: tuple[tuple[int, Any], ...] = (
        (daily, lambda t: t.date()),
        (weekly, lambda t: t.isocalendar()[:2]),
        (monthly, lambda t: (t.year, t.month)),
    )
    for count, period in periods:
        seen: set[Any] = set()
        for moment in newest_first:
            key = period(moment)
            if key not in seen and len(seen) < count:
                seen.add(key)
                kept.add(moment)
    return kept


def backups(folder: Path, database: str) -> list[tuple[datetime, Path]]:
    """The complete backups of one database (those with a manifest), oldest first."""
    pattern = re.compile(rf"^{re.escape(database)}_(\d{{8}}T\d{{6}}Z){re.escape(MANIFEST)}$")
    found = []
    for path in folder.glob(f"*{MANIFEST}"):
        match = pattern.match(path.name)
        if match:
            taken = datetime.strptime(match.group(1), STAMP).replace(tzinfo=UTC)
            found.append((taken, path))
    return sorted(found)


def prune(folder: Path, database: str, daily: int, weekly: int, monthly: int) -> list[str]:
    """Remove the backups the retention rule does not keep. Returns the dump names removed."""
    found = backups(folder, database)
    kept = keep([taken for taken, _ in found], daily, weekly, monthly)
    removed = []
    for taken, manifest in found:
        if taken in kept:
            continue
        dump = folder / f"{database}_{taken.strftime(STAMP)}.dump"
        # the manifest first: a half removed backup must not look complete
        for path in (manifest, dump.with_name(dump.name + ".sha256"), dump):
            path.unlink(missing_ok=True)
        removed.append(dump.name)
    return removed


async def backup(url: URL, folder: Path) -> tuple[Path, dict[str, Any]]:
    database = url.database or ""
    await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=True)
    began = time.perf_counter()
    taken = datetime.now(UTC)
    dump = folder / f"{database}_{taken.strftime(STAMP)}.dump"
    if dump.exists():
        raise SystemExit(f"{dump.name} already exists: wait a second and run again.")
    part = dump.with_name(dump.name + ".part")
    conn = await asyncpg.connect(plain(url))
    try:
        await conn.execute("SET idle_in_transaction_session_timeout = 0")
        await conn.execute("SET statement_timeout = 0")
        async with conn.transaction(isolation="repeatable_read", readonly=True):
            snapshot = await conn.fetchval("SELECT pg_export_snapshot()")
            server = await conn.fetchval("SHOW server_version")
            try:
                await asyncio.to_thread(
                    pg_command, "pg_dump", url, "-d", database, "-Fc",
                    f"--snapshot={snapshot}", "-f", str(part),
                )  # fmt: skip
                found = await facts(conn)
            except BaseException:
                part.unlink(missing_ok=True)
                raise
    finally:
        await conn.close()
    part.replace(dump)
    digest = checksum(dump)
    dump.with_name(dump.name + ".sha256").write_text(f"{digest}  {dump.name}\n", encoding="ascii")
    manifest = {
        "database": database,
        "taken_at": taken.isoformat(timespec="seconds"),
        "server_version": server,
        "file": dump.name,
        "bytes": dump.stat().st_size,
        "sha256": digest,
        "seconds": round(time.perf_counter() - began, 1),
        **found,
    }
    path = folder / f"{database}_{taken.strftime(STAMP)}{MANIFEST}"
    temporary = path.with_name(path.name + ".part")
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
    return path, manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up one database with pg_dump.")
    parser.add_argument("--url", default="", help="another server (else BACKUP_DATABASE_URL, .env)")
    parser.add_argument("--database", default="", help="another database on that server")
    parser.add_argument("--folder", default="", help="else BACKUP_DIR")
    parser.add_argument("--no-prune", dest="prune", action="store_false")
    args = parser.parse_args()
    url = source_url(args.url, args.database)
    folder = backup_dir(args.folder)
    path, manifest = asyncio.run(backup(url, folder))
    print(
        f"Backup of {manifest['database']}: {manifest['file']}, {manifest['bytes']:,} bytes, "
        f"{len(manifest['tables'])} tables, {sum(manifest['tables'].values()):,} rows, "
        f"{manifest['seconds']} s. Folder: {folder}"
    )
    if args.prune:
        s = get_settings()
        removed = prune(
            folder, manifest["database"],
            s.BACKUP_KEEP_DAILY, s.BACKUP_KEEP_WEEKLY, s.BACKUP_KEEP_MONTHLY,
        )  # fmt: skip
        print(f"Retention: {len(removed)} old backup(s) removed.")


if __name__ == "__main__":
    main()
