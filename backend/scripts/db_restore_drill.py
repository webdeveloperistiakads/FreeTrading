"""Prove that the newest backup can be restored, into a NEW empty database. Run it on a schedule.

    uv run python -m scripts.db_restore_drill                     # newest backup of the .env database
    uv run python -m scripts.db_restore_drill --database freya_scale
    uv run python -m scripts.db_restore_drill --keep              # leave the restored database

It checks the checksum, makes a database whose name contains "restore" (it refuses any other name,
and refuses a database that already exists), restores, and compares the table list, the rows of
every table, the money sums of the ledger and the payouts, and the migration with the manifest.
It prints PASS or FAIL with the time taken and ends with 0 or 1. After PASS the database it made is
removed again; after FAIL it stays for a look.

The server and an account that may create databases: --admin-url, else RESTORE_ADMIN_URL, else
LOCAL_PG_SUPERUSER_URL in backend/.env. A server that is not this computer needs --allow-remote.

Phase: D4
"""

import argparse
import asyncio
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import asyncpg
from sqlalchemy.engine import URL, make_url

from app.core.config import get_settings
from scripts.db_backup import (
    STAMP,
    backup_dir,
    backups,
    checksum,
    facts,
    pg_command,
    plain,
    source_url,
)
from scripts.env_file import read_values

LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def check_target(name: str) -> str:
    """Only a database named for this may be written to."""
    if "restore" not in name:
        raise SystemExit(f"Refusing: '{name}' does not have 'restore' in its name.")
    return name


def compare(manifest: dict[str, Any], found: dict[str, Any]) -> list[str]:
    """Every way the restored database differs from the manifest. Empty means equal."""
    problems = []
    wanted, got = manifest["tables"], found["tables"]
    problems += [f"table missing: {name}" for name in sorted(set(wanted) - set(got))]
    problems += [f"table not in the manifest: {name}" for name in sorted(set(got) - set(wanted))]
    problems += [
        f"rows of {name}: {got[name]} restored, {wanted[name]} in the manifest"
        for name in sorted(set(wanted) & set(got))
        if wanted[name] != got[name]
    ]
    for key in sorted(set(manifest["money"]) | set(found["money"])):
        before, after = manifest["money"].get(key), found["money"].get(key)
        if before != after:
            problems.append(f"money {key}: {after} restored, {before} in the manifest")
    if manifest["revision"] != found["revision"]:
        problems.append(
            f"migration: {found['revision']} restored, {manifest['revision']} in the manifest"
        )
    return problems


async def drill(manifest_path: Path, admin: URL, target: str) -> dict[str, Any]:
    check_target(target)
    manifest = json.loads(await asyncio.to_thread(manifest_path.read_text, "utf-8"))
    dump = manifest_path.parent / manifest["file"]
    began = time.perf_counter()
    if not dump.exists():
        return {"passed": False, "problems": [f"the dump {dump.name} is missing"], "seconds": 0}
    if checksum(dump) != manifest["sha256"]:
        problems = ["the checksum of the dump does not match: the file is damaged or was changed"]
        return {"passed": False, "problems": problems, "seconds": 0}
    conn = await asyncpg.connect(plain(admin.set(database="postgres")))
    try:
        if await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", target):
            raise SystemExit(
                f"Refusing: database {target} already exists. A drill needs a new one."
            )
        quoted = await conn.fetchval("SELECT quote_ident($1)", target)
        await conn.execute(f"CREATE DATABASE {quoted} TEMPLATE template0")
    finally:
        await conn.close()
    restore_began = time.perf_counter()
    try:
        await asyncio.to_thread(
            pg_command, "pg_restore", admin, "-d", target,
            "--no-owner", "--no-privileges", "--exit-on-error", str(dump),
        )  # fmt: skip
    except RuntimeError as exc:
        seconds = round(time.perf_counter() - began, 1)
        return {"passed": False, "problems": [str(exc)], "seconds": seconds}
    restored = time.perf_counter() - restore_began
    conn = await asyncpg.connect(plain(admin.set(database=target)))
    try:
        found = await facts(conn)
    finally:
        await conn.close()
    problems = compare(manifest, found)
    return {
        "passed": not problems,
        "problems": problems,
        "restore_seconds": round(restored, 1),
        "seconds": round(time.perf_counter() - began, 1),
        "tables": len(found["tables"]),
        "rows": sum(found["tables"].values()),
        "money": found["money"],
    }


async def drop(admin: URL, target: str) -> None:
    check_target(target)
    conn = await asyncpg.connect(plain(admin.set(database="postgres")))
    try:
        quoted = await conn.fetchval("SELECT quote_ident($1)", target)
        await conn.execute(f"DROP DATABASE IF EXISTS {quoted} WITH (FORCE)")
    finally:
        await conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore the newest backup and compare it.")
    parser.add_argument("--database", default="", help="whose backups (else the .env database)")
    parser.add_argument("--folder", default="", help="else BACKUP_DIR")
    parser.add_argument("--target", default="", help="the new database; must contain 'restore'")
    parser.add_argument("--admin-url", default="")
    parser.add_argument("--allow-remote", action="store_true")
    parser.add_argument("--keep", action="store_true", help="keep the restored database")
    args = parser.parse_args()
    chosen = (
        args.admin_url
        or get_settings().RESTORE_ADMIN_URL
        or read_values().get("LOCAL_PG_SUPERUSER_URL", "")
    )
    if not chosen:
        raise SystemExit("Give --admin-url or set RESTORE_ADMIN_URL.")
    admin = make_url(chosen).set(drivername="postgresql")
    if admin.host not in LOCAL_HOSTS and not args.allow_remote:
        raise SystemExit("That is not this computer. Add --allow-remote if you really mean it.")
    database = args.database or source_url().database or ""
    folder = backup_dir(args.folder)
    found = backups(folder, database)
    if not found:
        print(f"FAIL: no backup of {database} in {folder}")
        raise SystemExit(1)
    taken, manifest = found[-1]
    target = args.target or f"{database}_restore_{datetime.now(UTC).strftime(STAMP).lower()}"
    result = asyncio.run(drill(manifest, admin, target))
    age = (datetime.now(UTC) - taken).total_seconds() / 3600
    print(f"Backup: {manifest.name} ({age:.1f} hours old)")
    for problem in result["problems"]:
        print(f"  {problem}")
    if not result["passed"]:
        print(f"FAIL after {result['seconds']} s. Database {target} is left for a look.")
        raise SystemExit(1)
    money = ", ".join(f"{key} {value}" for key, value in result["money"].items())
    print(
        f"PASS: {result['tables']} tables and {result['rows']:,} rows match; {money}. "
        f"Restore {result['restore_seconds']} s, whole drill {result['seconds']} s."
    )
    if args.keep:
        print(f"Kept: database {target}")
    else:
        asyncio.run(drop(admin, target))


if __name__ == "__main__":
    main()
