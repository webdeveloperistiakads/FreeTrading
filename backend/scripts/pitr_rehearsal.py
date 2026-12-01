"""Point in time recovery, rehearsed on a THROWAWAY cluster (port 5546). It never touches 5544.

    uv run python -m scripts.pitr_rehearsal                       # a small made-up table
    uv run python -m scripts.pitr_rehearsal --dump <file.dump>    # with a copy of a backup in it
    uv run python -m scripts.pitr_rehearsal --keep                # leave the files for a look

Round 1, "somebody damaged the data":
    new cluster with archive_mode on -> base backup -> new rows -> note the time and a marker row
    -> empty the money ledger and delete rows on purpose -> stop -> put the base backup back
    -> recover to just before the damage -> check that the data is back and the damage is gone.
Round 2, "the database disk is gone":
    new base backup -> one row a second -> kill the server and delete its data folder -> restore
    from the base backup and the archive alone -> count the seconds of rows that are lost.

Every PostgreSQL command is run by scripts/pg_cluster.py; docs/db-recovery.md writes them out.
It ends with 0 only when every check passed, and stops the cluster in every case.

Phase: D4
"""

import argparse
import asyncio
import json
import os
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import asyncpg

from scripts.db_backup import facts, pg_command, source_url
from scripts.pg_cluster import Cluster, conf_value, make_folder, rehearsal_root, remove_folder

PORT = 5546
DATABASE = "pitr_rehearsal"
ARCHIVE_TIMEOUT = 60  # seconds: an unfinished WAL file is archived at least this often
ROWS = 1000
# Must be cleared after a recovery. Left in place they travel into the next base backup, and the
# next restore stops at the old time (the first run of this rehearsal lost every row that way).
RECOVERY_SETTINGS = (
    "restore_command",
    "recovery_target_time",
    "recovery_target_inclusive",
    "recovery_target_action",
)


def archive_command(archive: Path) -> str:
    """Copy a finished WAL file; fail, do not overwrite, when the name is already there."""
    if os.name == "nt":
        target = f'"{archive}\\%f"'
        return f'if not exist {target} (copy "%p" {target} >nul) else (exit 1)'
    return f'test ! -f "{archive}/%f" && cp "%p" "{archive}/%f"'


def restore_command(archive: Path) -> str:
    if os.name == "nt":
        return f'copy "{archive}\\%f" "%p" >nul'
    return f'cp "{archive}/%f" "%p"'


def folder_size(folder: Path) -> int:
    return sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())


def say(text: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {text}", flush=True)


async def load(cluster: Cluster, dump: str) -> None:
    conn = await cluster.connect()
    try:
        await conn.execute(f"CREATE DATABASE {DATABASE} TEMPLATE template0")
    finally:
        await conn.close()
    if dump:
        url = source_url(cluster.url(DATABASE))
        await asyncio.to_thread(
            pg_command, "pg_restore", url, "-d", DATABASE,
            "--no-owner", "--no-privileges", "--exit-on-error", dump,
        )  # fmt: skip
    conn = await cluster.connect(DATABASE)
    try:
        await conn.execute(
            "CREATE TABLE rehearsal_rows (id bigserial PRIMARY KEY, note text NOT NULL, "
            "at timestamptz NOT NULL DEFAULT clock_timestamp())"
        )
        await conn.execute(
            "INSERT INTO rehearsal_rows (note) SELECT 'before base backup' "
            "FROM generate_series(1, $1)",
            ROWS,
        )
    finally:
        await conn.close()


async def snapshot(cluster: Cluster) -> dict[str, Any]:
    conn = await cluster.connect(DATABASE)
    try:
        found = await facts(conn)
        found["notes"] = {
            row["note"]: row["n"]
            for row in await conn.fetch(
                "SELECT note, count(*) AS n FROM rehearsal_rows GROUP BY note"
            )
        }
    finally:
        await conn.close()
    return found


async def damage(cluster: Cluster) -> list[str]:
    conn = await cluster.connect(DATABASE)
    done = []
    try:
        if await conn.fetchval("SELECT to_regclass('seller_ledger_entries') IS NOT NULL"):
            # the trigger stops UPDATE and DELETE; TRUNCATE by an administrator still empties it
            await conn.execute("TRUNCATE seller_ledger_entries")
            done.append("emptied the money ledger")
            await conn.execute("DELETE FROM order_status_events")
            done.append("deleted every order status event")
        await conn.execute("DELETE FROM rehearsal_rows")
        done.append("deleted every rehearsal row")
        await conn.execute("INSERT INTO rehearsal_rows (note) VALUES ('after the damage')")
    finally:
        await conn.close()
    return done


async def recover(cluster: Cluster, base: Path, archive: Path, target: str | None) -> None:
    """The restore itself: copy the base backup back, say how far to replay, start, wait."""
    shutil.copytree(base, cluster.data)
    settings = {"restore_command": conf_value(restore_command(archive))}
    if target:
        settings |= {
            "recovery_target_time": conf_value(target),
            "recovery_target_inclusive": "off",
            "recovery_target_action": conf_value("promote"),
        }
    cluster.configure(settings)
    (cluster.data / "recovery.signal").touch()
    await asyncio.to_thread(cluster.start, 600)
    await cluster.wait_until("SELECT NOT pg_is_in_recovery()", 600)
    for name in RECOVERY_SETTINGS:
        await cluster.value(f"ALTER SYSTEM RESET {name}")
    await cluster.value("SELECT pg_reload_conf()")


async def round_damage(cluster: Cluster, root: Path, archive: Path) -> dict[str, Any]:
    base = root / "base_1"
    base_seconds = cluster.base_backup(base)
    say(f"base backup: {folder_size(base):,} bytes in {base_seconds:.1f} s")
    conn = await cluster.connect(DATABASE)
    try:
        await conn.execute(
            "INSERT INTO rehearsal_rows (note) SELECT 'after base backup' "
            "FROM generate_series(1, $1)",
            ROWS,
        )
        await conn.execute("INSERT INTO rehearsal_rows (note) VALUES ('MARKER')")
    finally:
        await conn.close()
    good = await snapshot(cluster)
    target = str(await cluster.value("SELECT clock_timestamp()::text"))
    say(f"marker written; good state noted at {target}")
    await asyncio.sleep(2)
    done = await damage(cluster)
    say("damage: " + ", ".join(done))
    broken = await snapshot(cluster)
    await cluster.value("SELECT pg_switch_wal()")
    # the file with the damage in it is in the archive before the server stops
    await cluster.wait_until(
        "SELECT last_archived_time IS NOT NULL AND "
        "last_archived_wal >= (SELECT pg_walfile_name(pg_current_wal_lsn() - 1)) "
        "FROM pg_stat_archiver",
        120,
    )

    began = time.perf_counter()
    cluster.stop()
    damaged = root / "data_damaged"
    cluster.data.rename(damaged)  # kept: never delete the damaged data before the check
    copy_began = time.perf_counter()
    await recover(cluster, base, archive, target)
    seconds = time.perf_counter() - began
    say(f"recovered to {target} in {seconds:.1f} s")
    restored = await snapshot(cluster)
    checks = {
        "every table has the rows it had": restored["tables"] == good["tables"],
        "money sums are back": restored["money"] == good["money"],
        "the marker row is there": restored["notes"].get("MARKER") == 1,
        "rows written after the base backup are there": (
            restored["notes"].get("after base backup") == ROWS
        ),
        "the row written after the damage is gone": "after the damage" not in restored["notes"],
        "the damage did happen": broken["tables"] != good["tables"],
    }
    return {
        "base_backup_bytes": folder_size(base),
        "base_backup_seconds": round(base_seconds, 1),
        "target_time": target,
        "damage": done,
        "recovery_seconds": round(seconds, 1),
        "of_which_before_copy_seconds": round(copy_began - began, 1),
        "rows_total": sum(good["tables"].values()),
        "money": good["money"],
        "checks": checks,
    }


async def round_lost_disk(
    cluster: Cluster, root: Path, archive: Path, seconds: int
) -> dict[str, Any]:
    base = root / "base_2"
    cluster.base_backup(base)
    conn = await cluster.connect(DATABASE)
    written = 0
    last = datetime.now(UTC)
    try:
        await conn.execute("DELETE FROM rehearsal_rows WHERE note = 'every second'")
        say(f"writing one row a second for {seconds} s")
        for _ in range(seconds):
            last = await conn.fetchval(
                "INSERT INTO rehearsal_rows (note) VALUES ('every second') RETURNING at"
            )
            written += 1
            await asyncio.sleep(1)
    finally:
        conn.terminate()
    began = time.perf_counter()
    cluster.stop("immediate")  # as if the power went
    shutil.rmtree(cluster.data)  # and the disk with it
    say("server killed and its data folder deleted")
    await recover(cluster, base, archive, None)
    recovery = time.perf_counter() - began
    conn = await cluster.connect(DATABASE)
    try:
        row = await conn.fetchrow(
            "SELECT count(*) AS n, max(at) AS last FROM rehearsal_rows WHERE note = 'every second'"
        )
    finally:
        await conn.close()
    lost = written - row["n"]
    lost_seconds = (last - row["last"]).total_seconds() if row["last"] else float(seconds)
    say(f"recovered in {recovery:.1f} s; {lost} of {written} rows lost")
    return {
        "written": written,
        "recovered": row["n"],
        "lost_rows": lost,
        "lost_seconds": round(lost_seconds, 1),
        "archive_timeout_seconds": ARCHIVE_TIMEOUT,
        "recovery_seconds": round(recovery, 1),
        "checks": {
            "rows from before the last archived file are there": row["n"] > 0 or seconds <= 60,
            "not more than one archive period was lost": lost_seconds <= ARCHIVE_TIMEOUT + 10,
        },
    }


async def rehearse(args: argparse.Namespace) -> dict[str, Any]:
    root = make_folder(rehearsal_root() / "pitr")
    archive = root / "wal_archive"
    archive.mkdir()
    cluster = Cluster(root / "data", args.port)
    began = time.perf_counter()
    try:
        cluster.init(
            {
                "wal_level": "replica",
                "archive_mode": "on",
                "archive_command": conf_value(archive_command(archive)),
                "archive_timeout": str(ARCHIVE_TIMEOUT),
            }
        )
        cluster.start()
        say(f"cluster on port {args.port} in {root}")
        await load(cluster, args.dump)
        say("data loaded")
        result: dict[str, Any] = {"damage": await round_damage(cluster, root, archive)}
        if args.lost_disk_seconds:
            result["lost_disk"] = await round_lost_disk(
                cluster, root, archive, args.lost_disk_seconds
            )
        result["archive_bytes"] = folder_size(archive)
    finally:
        try:
            cluster.stop()
        except (RuntimeError, asyncpg.PostgresError) as exc:
            say(f"could not stop the cluster: {exc}")
        say("cluster stopped")
        if not args.keep and not cluster.running():
            remove_folder(root)
    result["whole_rehearsal_seconds"] = round(time.perf_counter() - began, 1)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Rehearse point in time recovery.")
    parser.add_argument("--dump", default="", help="a pg_dump -Fc file to fill the cluster with")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--lost-disk-seconds", type=int, default=100, help="0 skips round 2")
    parser.add_argument("--keep", action="store_true")
    result = asyncio.run(rehearse(parser.parse_args()))
    print(json.dumps(result, indent=2, default=str))
    checks = {
        f"{part}: {name}": passed
        for part in ("damage", "lost_disk")
        for name, passed in result.get(part, {}).get("checks", {}).items()
    }
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    raise SystemExit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
