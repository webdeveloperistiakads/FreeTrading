"""A streaming read replica, rehearsed with the real application on two THROWAWAY clusters.

    uv run python -m scripts.replica_rehearsal                  # primary 5546, replica 5547
    uv run python -m scripts.replica_rehearsal --outage 10 --keep

It makes a primary, migrates it, adds a standby with `pg_basebackup -R`, points DATABASE_URL at the
first and DATABASE_READ_URL at the second, and then, through the API:

1. shows that reports, the audit log and the SMS log are read from the replica, while an order the
   customer has just placed is read from the primary;
2. holds the replica back past DB_REPLICA_MAX_LAG_SECONDS and sees the reads move to the primary;
3. writes 10,000 rows and measures how long the replica needs;
4. stops the replica under a running read, keeps it stopped (--outage seconds) while the pages are
   asked again and again, starts it and sees the reads return.

Redis is a stand-in inside this process. Nothing is sent anywhere. It ends with 0 only when every
check passed, and stops both clusters in every case.

Phase: D8
"""

import argparse
import asyncio
import json
import os
import secrets
import statistics
import subprocess  # nosec B404
import sys
import time
from pathlib import Path
from typing import Any

from scripts.db_roles import Roles, create_roles
from scripts.pg_cluster import Cluster, conf_value, make_folder, rehearsal_root, remove_folder

DATABASE = "freya_replica_rehearsal"
ROWS = 10_000
V = "/api/v1"
PAGES = (
    f"{V}/admin/reports/summary",
    f"{V}/admin/reports/orders.csv",
    f"{V}/admin/reports/ledger.csv",
    f"{V}/admin/audit-logs?limit=5",
    f"{V}/admin/sms-messages",
    f"{V}/admin/sms-messages/summary",
)
BACKEND = Path(__file__).resolve().parents[1]
INSERT_AUDIT = (
    "INSERT INTO audit_logs (id, action, entity_type, entity_id) "
    "SELECT gen_random_uuid(), $1, 'rehearsal', n::text FROM generate_series(1, $2::int) n"
)

checks: dict[str, bool] = {}


def say(text: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def check(name: str, passed: bool) -> None:
    checks[name] = bool(passed)
    say(f"{'PASS' if passed else 'FAIL'}  {name}")


def application_urls(port: int, passwords: dict[str, str], role: str) -> str:
    return f"postgresql+asyncpg://{role}:{passwords[role]}@127.0.0.1:{port}/{DATABASE}"


async def build(root: Path, ports: tuple[int, int], limit: int) -> tuple[Cluster, Cluster, dict]:
    roles = Roles()
    primary = Cluster(root / "primary", ports[0])
    replica = Cluster(root / "replica", ports[1], primary.password)
    primary.init({"wal_level": "replica", "max_wal_senders": "5", "wal_keep_size": "'512MB'"})
    primary.start()
    passwords = {r: secrets.token_hex(24) for r in (roles.owner, roles.app, roles.readonly)}
    await create_roles(primary.url(), DATABASE, passwords, roles)
    os.environ.update(
        {
            "ENV": "development",
            "DATABASE_URL": application_urls(ports[0], passwords, roles.app),
            "DATABASE_MIGRATE_URL": application_urls(ports[0], passwords, roles.owner),
            "DATABASE_READ_URL": application_urls(ports[1], passwords, roles.readonly),
            "DB_REPLICA_MAX_LAG_SECONDS": str(limit),
            "SMS_PROVIDER": "fake",
            "SEARCH_PROVIDER": "fake",
        }
    )
    for command in (
        ("-m", "alembic", "upgrade", "head"),
        ("-m", "scripts.import_locations"),
    ):
        done = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, *command],
            cwd=BACKEND,
            check=False,
            capture_output=True,
        )  # nosec B603
        if done.returncode:
            raise RuntimeError(done.stderr.decode(errors="replace")[-3000:])
    say("primary ready and migrated")
    seconds = primary.base_backup(replica.data, "-R")
    replica.configure(
        {
            "port": str(ports[1]),
            # the throwaway password, so the standby can log in to follow the primary
            "primary_conninfo": conf_value(
                f"host=127.0.0.1 port={ports[0]} user=postgres password={primary.password}"
            ),
        }
    )
    replica.start()
    await replica.wait_until("SELECT pg_is_in_recovery()", 60)
    await primary.wait_until(
        "SELECT count(*) = 1 FROM pg_stat_replication WHERE state = 'streaming'", 60
    )
    say(f"replica streaming (pg_basebackup -R took {seconds:.1f} s)")
    return primary, replica, {"base_backup_seconds": round(seconds, 1)}


async def caught_up(primary: Cluster, replica: Cluster, seconds: float = 120) -> float:
    position = await primary.value("SELECT pg_current_wal_lsn()::text")
    return await replica.wait_until(
        f"SELECT pg_last_wal_replay_lsn() >= '{position}'::pg_lsn", seconds
    )


async def measure_lag(primary: Cluster, replica: Cluster) -> dict[str, Any]:
    """10,000 rows in one transaction, then 10,000 in 100 transactions."""
    conn = await primary.connect(DATABASE)
    follower = await replica.connect(DATABASE)
    try:
        await caught_up(primary, replica)
        began = time.perf_counter()
        await conn.execute(INSERT_AUDIT, "lag.one", ROWS)
        written = time.perf_counter() - began
        one = await caught_up(primary, replica)
        behind: list[int] = []
        waits: list[float] = []
        for _ in range(100):
            await conn.execute(INSERT_AUDIT, "lag.many", ROWS // 100)
            position = await conn.fetchval("SELECT pg_current_wal_lsn()::text")
            behind.append(
                int(
                    await follower.fetchval(
                        "SELECT greatest(pg_wal_lsn_diff($1::text::pg_lsn, "
                        "pg_last_wal_replay_lsn()), 0)",
                        position,
                    )
                )
            )
            began = time.perf_counter()
            while not await follower.fetchval(  # noqa: ASYNC110 (another server)
                "SELECT pg_last_wal_replay_lsn() >= $1::text::pg_lsn", position
            ):
                await asyncio.sleep(0.001)
            waits.append(time.perf_counter() - began)
        count = await follower.fetchval(
            "SELECT count(*) FROM audit_logs WHERE entity_type = 'rehearsal'"
        )
    finally:
        await conn.close()
        await follower.close()
    check("all 20,000 rows arrived on the replica", count == 2 * ROWS)
    return {
        "one_transaction_write_seconds": round(written, 3),
        "one_transaction_lag_after_commit_seconds": round(one, 3),
        "per_commit_lag_median_ms": round(statistics.median(waits) * 1000, 1),
        "per_commit_lag_max_ms": round(max(waits) * 1000, 1),
        "behind_right_after_commit_max_bytes": max(behind),
    }


async def drive(args: argparse.Namespace, primary: Cluster, replica: Cluster) -> dict[str, Any]:
    # imported only now: the settings and the engines read the addresses set above
    import httpx
    from fakeredis import FakeAsyncRedis

    from app.core import database
    from app.core.permissions import Role
    from app.core.redis import set_redis
    from app.db_models import load_all_models
    from app.main import create_app
    from app.modules.admin.dependencies import build_admin_service
    from tests.factories import DEFAULT_PASSWORD, create_user
    from tests.factories.checkout import fill, make_buyer, order

    load_all_models()
    set_redis(FakeAsyncRedis(decode_responses=True))
    gate = database.replica
    assert gate is not None  # noqa: S101
    gate.check_seconds = 0.5
    app = create_app()
    result: dict[str, Any] = {}
    async with database.SessionLocal() as session:
        admin = await create_user(session, roles=(Role.ADMIN,))
        buyer = await make_buyer(session)
        customer = await session.get(type(admin), buyer.user_id)
        assert customer is not None  # noqa: S101
        await session.commit()

    def client() -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=60
        )

    async def audit(action: str) -> None:
        async with database.SessionLocal() as session:
            await build_admin_service(session).record_audit(action=action, entity_type="probe")
            await session.commit()

    async with client() as staff, client() as shopper:
        for http, phone in ((staff, admin.phone), (shopper, customer.phone)):
            answer = await http.post(
                f"{V}/auth/login", json={"identifier": phone, "password": DEFAULT_PASSWORD}
            )
            answer.raise_for_status()

        async def seen(action: str) -> bool:
            answer = await staff.get(f"{V}/admin/audit-logs", params={"action": action})
            answer.raise_for_status()
            return bool(answer.json()["items"])

        async def pages() -> list[tuple[int, float]]:
            found = []
            for path in PAGES:
                began = time.perf_counter()
                answer = await staff.get(path)
                found.append((answer.status_code, time.perf_counter() - began))
            return found

        # 1. who reads from where
        await audit("probe.start")
        await caught_up(primary, replica)
        await asyncio.sleep(1)
        check("every report and list answers", all(code == 200 for code, _ in await pages()))
        check("the gate uses the replica", (await gate.look()).usable)
        await replica.value("SELECT pg_wal_replay_pause()")
        await audit("probe.held")
        async with database.SessionLocal() as session:
            await fill(session, buyer)
            placed = await order(session, buyer)
            await session.commit()
        number = placed.order_number
        check("the audit log is read from the replica", not await seen("probe.held"))
        mine = await shopper.get(f"{V}/orders/{number}")
        listed = await shopper.get(f"{V}/orders")
        check(
            "an order just placed is read from the primary",
            mine.status_code == 200 and number in listed.text,
        )
        check(
            "the replica does not have that order yet",
            await replica.value(
                "SELECT count(*) = 0 FROM orders WHERE number = $1", number, database=DATABASE
            ),
        )

        # 2. too far behind
        say(f"holding the replica back past {args.limit} s")
        await asyncio.sleep(args.limit + 2)
        verdict = await gate.look()
        check("past the limit the gate refuses the replica", not verdict.usable)
        result["lag_when_refused_seconds"] = round(verdict.lag_seconds or 0, 1)
        check("then the audit log is read from the primary", await seen("probe.held"))
        check("and every page still answers", all(code == 200 for code, _ in await pages()))
        metrics = (await staff.get("/metrics")).text
        check("/metrics says the replica is not used", "freya_replica_usable 0" in metrics)
        await replica.value("SELECT pg_wal_replay_resume()")
        await caught_up(primary, replica)
        await asyncio.sleep(1)
        check("caught up, the replica is used again", (await gate.look()).usable)

        # 3. lag under load
        result["lag_10000_rows"] = await measure_lag(primary, replica)
        say(f"lag: {result['lag_10000_rows']}")

        # 4. the replica dies during a read, stays dead, comes back
        gate.check_seconds = args.check_seconds
        async with database.ReadSessionLocal() as session:  # type: ignore[misc]
            from sqlalchemy import text

            await session.execute(text("SELECT 1"))
            running = asyncio.create_task(
                session.execute(text("SELECT pg_is_in_recovery() FROM pg_sleep(3)"))
            )
            await asyncio.sleep(1)
            await asyncio.to_thread(replica.stop, "immediate")
            on_standby = (await running).scalar_one()
        check("a read running when the replica died is answered by the primary", not on_standby)
        say(f"replica stopped for {args.outage} s")
        stopped = time.perf_counter()
        answers: list[tuple[int, float]] = []
        while time.perf_counter() - stopped < args.outage:
            answers += await pages()
            await audit("probe.outage")
            await asyncio.sleep(2)
        wrong = sorted({code for code, _ in answers if code != 200})
        check(f"{len(answers)} requests during the outage, none failed", not wrong)
        check("a write made during the outage is listed", await seen("probe.outage"))
        times = [seconds for _, seconds in answers]
        result["outage"] = {
            "seconds": args.outage,
            "requests": len(answers),
            "failed": len([code for code, _ in answers if code != 200]),
            "median_ms": round(statistics.median(times) * 1000, 1),
            "slowest_ms": round(max(times) * 1000, 1),
        }
        began = time.perf_counter()
        await asyncio.to_thread(replica.start)
        await caught_up(primary, replica)
        result["replica_catch_up_seconds"] = round(time.perf_counter() - began, 2)
        while not (await gate.look()).usable and time.perf_counter() - began < 60:  # noqa: ASYNC110
            await asyncio.sleep(0.5)
        result["reads_return_after_seconds"] = round(time.perf_counter() - began, 2)
        check("after the restart the replica is used again", (await gate.look()).usable)
        check("and every page answers", all(code == 200 for code, _ in await pages()))
    await database.engine.dispose()
    return result


async def rehearse(args: argparse.Namespace) -> dict[str, Any]:
    root = make_folder(rehearsal_root() / "replica")
    try:
        primary, replica, result = await build(root, (args.port, args.replica_port), args.limit)
        result |= await drive(args, primary, replica)
    finally:
        both = [Cluster(root / "replica", args.replica_port), Cluster(root / "primary", args.port)]
        for cluster in both:
            try:
                cluster.stop()
            except RuntimeError as exc:
                say(f"could not stop {cluster.data.name}: {exc}")
        say("both clusters stopped")
        if not args.keep and not any(c.running() for c in both):
            remove_folder(root)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Rehearse a read replica.")
    parser.add_argument("--port", type=int, default=5546)
    parser.add_argument("--replica-port", type=int, default=5547)
    parser.add_argument("--limit", type=int, default=30, help="DB_REPLICA_MAX_LAG_SECONDS")
    parser.add_argument("--check-seconds", type=float, default=5, help="how often the gate looks")
    parser.add_argument("--outage", type=int, default=60, help="seconds the replica stays stopped")
    parser.add_argument("--keep", action="store_true")
    result = asyncio.run(rehearse(parser.parse_args()))
    result["checks"] = checks
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if checks and all(checks.values()) else 1)


if __name__ == "__main__":
    main()
