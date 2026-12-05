"""Look after the monthly partitions (docs/db-partitioning.md).

    uv run python -m scripts.db_partitions status
    uv run python -m scripts.db_partitions create [--dry-run]      # the next 3 months
    uv run python -m scripts.db_partitions archive [--dry-run]     # old months, to files, then drop
    uv run python -m scripts.db_partitions run [--dry-run]         # create, then archive
    uv run python -m scripts.db_partitions old [--drop]            # the copies a migration kept
    uv run python -m scripts.db_partitions restore <manifest.json> # one archived month, aside

It connects with --url, else DATABASE_MIGRATE_URL, else DATABASE_URL. Everything but "status" and
"create" needs the owner of the tables. --dry-run changes nothing and says what would be done.

The timed job "maintenance.partitions" makes the months ahead by itself. It archives only where
PARTITION_AUTO_ARCHIVE is true.

Phase: D9
"""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

import asyncpg
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.core.partition_archive import archive, archive_dir, load, verify
from app.core.partitions import (
    MONTHS_AHEAD,
    OLD_SUFFIX,
    TABLES,
    create_ahead,
    keep_months,
    missing,
    month_of,
    this_month,
)

PARTITIONS = """
    SELECT p.relname AS table, c.relname AS name, pg_total_relation_size(c.oid) AS bytes,
           greatest(c.reltuples, 0)::bigint AS rows
    FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid
    JOIN pg_class p ON p.oid = i.inhparent JOIN pg_namespace n ON n.oid = p.relnamespace
    WHERE n.nspname = 'public' AND p.relname = ANY ($1::text[]) ORDER BY 1, 2"""


def owner_url(given: str = "") -> str:
    s = get_settings()
    return (given or s.DATABASE_MIGRATE_URL or s.DATABASE_URL).replace("+asyncpg", "")


async def attached(conn: asyncpg.Connection) -> list[Any]:
    return list(await conn.fetch(PARTITIONS, list(TABLES)))


async def status(conn: asyncpg.Connection) -> list[str]:
    rows = await attached(conn)
    lines = []
    for table in TABLES:
        mine = [r for r in rows if r["table"] == table]
        named = sorted(r["name"] for r in mine if month_of(r["name"]))
        waiting = await conn.fetchval(f"SELECT count(*) FROM {table}_default")  # noqa: S608
        lines.append(
            f"{table}: {len(named)} months ({named[0] if named else '-'} .. "
            f"{named[-1] if named else '-'}), keeps {keep_months(table, get_settings())}, "
            f"{waiting} rows in the default partition, "
            f"{sum(r['bytes'] for r in mine) / 1_048_576:.1f} MB"
        )
    gone = missing({r["name"] for r in rows}, this_month())
    lines.append(f"Missing for this month and {MONTHS_AHEAD} ahead: {', '.join(gone) or 'none'}")
    return lines


async def create(url: str, dry_run: bool = False) -> tuple[list[str], int]:
    engine = create_async_engine(url.replace("postgresql://", "postgresql+asyncpg://", 1))
    try:
        async with AsyncSession(engine) as session:
            made, failed = await create_ahead(session, dry_run=dry_run)
    finally:
        await engine.dispose()
    verb = "would create" if dry_run else "created"
    lines = [f"{verb} {name}" for name in made] + [f"FAILED {name}" for name in failed]
    return lines or ["Nothing to create."], 1 if failed else 0


async def old_copies(conn: asyncpg.Connection, drop: bool) -> tuple[list[str], bool]:
    """Compare every table a migration kept with the new one: each old row must be in the new
    table with the same id. Drop it only when asked and nothing is missing."""
    lines, good = [], True
    for table in TABLES:
        old = table + OLD_SUFFIX
        if not await conn.fetchval("SELECT to_regclass('public.' || $1)::text", old):
            continue
        total = await conn.fetchval(f"SELECT count(*) FROM {old}", timeout=3600)  # noqa: S608
        lost = await conn.fetchval(
            f"SELECT count(*) FROM {old} o WHERE NOT EXISTS "  # noqa: S608
            f"(SELECT 1 FROM {table} n WHERE n.id = o.id AND n.created_at = o.created_at)",
            timeout=3600,
        )
        good = good and not lost
        line = f"{old}: {total:,} rows, {lost:,} of them not in {table}"
        if drop and not lost:
            await conn.execute(f"DROP TABLE {old}")
            line += ": dropped"
        lines.append(line)
    return lines or ["No kept copies."], good


async def restore(conn: asyncpg.Connection, manifest_path: Path) -> str:
    """Load an archived month into a table of its own, "restored_<partition>", beside the others."""
    manifest = json.loads(await asyncio.to_thread(manifest_path.read_text, "utf-8"))
    if manifest["table"] not in TABLES or not month_of(manifest["partition"]):
        raise SystemExit("Not an archive manifest.")
    target = f"restored_{manifest['partition']}"
    async with conn.transaction():
        await conn.execute(f"CREATE TABLE {target} (LIKE {manifest['table']} INCLUDING DEFAULTS)")
        await load(conn, manifest, manifest_path.parent / manifest["file"], target)
        await verify(conn, manifest_path, target)
    return f"{manifest['rows']:,} rows are in {target}. Drop it when you have what you need."


async def run(args: argparse.Namespace) -> int:
    url = owner_url(args.url)
    code = 0
    if args.action in ("create", "run"):
        lines, code = await create(url, args.dry_run)
        print("\n".join(lines))
    if args.action in ("status", "old", "restore"):
        conn = await asyncpg.connect(url)
        try:
            if args.action == "status":
                print("\n".join(await status(conn)))
            elif args.action == "old":
                lines, good = await old_copies(conn, args.drop and not args.dry_run)
                print("\n".join(lines))
                code = 0 if good else 1
            else:
                print(await restore(conn, Path(args.manifest)))
        finally:
            await conn.close()
    if args.action in ("archive", "run"):
        found = await archive(url, dry_run=args.dry_run)
        for item in found:
            print(", ".join(f"{key} {value}" for key, value in item.items()))
        print(f"{len(found)} old month(s). Folder: {archive_dir()}" if found else "Nothing is old.")
        code = 1 if any("failed" in item for item in found) else code
    return code


def main() -> None:
    parser = argparse.ArgumentParser(description="Monthly partitions: create and archive.")
    parser.add_argument("action", choices=("status", "create", "archive", "run", "old", "restore"))
    parser.add_argument("manifest", nargs="?", help="for restore")
    parser.add_argument("--url", default="")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--drop", action="store_true", help="with old: drop copies that check out")
    args = parser.parse_args()
    if args.action == "restore" and not args.manifest:
        parser.error("restore needs the manifest file")
    raise SystemExit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
