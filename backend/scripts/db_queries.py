"""The important pages against a large throwaway database: their statements and query plans.

    uv run python -m scripts.with_database freya_scale -- \
        uv run python -m scripts.db_queries --out results/before.json
    ... add indexes ...
    uv run python -m scripts.with_database freya_scale -- \
        uv run python -m scripts.db_queries --out results/after.json --same results/before.json

It calls each endpoint inside this process (no server, an in-memory Redis), keeps every statement
the application sends, and runs EXPLAIN (ANALYZE, BUFFERS) on the slowest of each page. With
--same it explains the very same statement and values as the earlier run, so the two compare.
Every EXPLAIN is rolled back; the pages that write (cart, place order) write to the throwaway
database only. Fill the database first with scripts.db_seed_scale.

The .json file holds the readable numbers, the .pickle beside it the statements and their values.

Phase: D2
"""

import argparse
import asyncio
import json
import pickle  # nosec B403
import statistics
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import fakeredis
import httpx
from sqlalchemy import event, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import ReadSessionLocal, engine
from app.core.permissions import Role
from app.core.redis import set_redis
from app.db_models import load_all_models
from app.main import create_app
from app.modules.users.dependencies import build_users_service
from app.workers.celery_app import celery_app
from scripts.db_seed_scale import NOW, PASSWORD, ident, phone
from scripts.with_database import is_throwaway

V = "/api/v1"
ADMIN_PHONE = "+8801799999999"
BIG_ROWS = 10_000
Call = Callable[[], Awaitable[httpx.Response]]


class Capture:
    def __init__(self) -> None:
        self.on = False
        self.seen: list[tuple[float, str, Any]] = []

    def before(
        self, conn: Any, cursor: Any, sql: str, params: Any, context: Any, many: bool
    ) -> None:
        context._started = time.perf_counter()

    def after(
        self, conn: Any, cursor: Any, sql: str, params: Any, context: Any, many: bool
    ) -> None:
        if self.on and not many and sql.lstrip().split()[0].upper() in (
            "SELECT", "UPDATE", "DELETE", "INSERT", "WITH",
        ):  # fmt: skip
            self.seen.append(((time.perf_counter() - context._started) * 1000, sql, params))


async def explain(sql: str, params: Any) -> dict[str, Any]:
    """Three runs; the times are the median, the plan that of the last run. Rolled back."""
    times: list[float] = []
    plan: dict[str, Any] = {}
    async with engine.connect() as conn:
        for _ in range(3):
            result = await conn.exec_driver_sql(
                "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, params
            )
            raw = result.scalar_one()
            plan = (json.loads(raw) if isinstance(raw, str) else raw)[0]
            times.append(plan["Execution Time"])
            await conn.rollback()
    nodes: list[str] = []
    indexes: list[str] = []
    big: list[str] = []

    def walk(node: dict[str, Any]) -> None:
        kind = node["Node Type"]
        table = node.get("Relation Name")
        if table or "Sort" in kind:
            nodes.append(f"{kind} {table or ''}".strip())
        if "Index Name" in node:
            indexes.append(node["Index Name"])
        read = (node.get("Actual Rows", 0) + node.get("Rows Removed by Filter", 0)) * node.get(
            "Actual Loops", 1
        )
        if kind in ("Seq Scan", "Parallel Seq Scan") and read >= BIG_ROWS:
            big.append(f"sequential scan of {table} ({read:,} rows)")
        if kind == "Sort" and node.get("Sort Space Type") == "Disk":
            big.append("sort on disk")
        for child in node.get("Plans", []):
            walk(child)

    root = plan["Plan"]
    walk(root)
    return {
        "ms": round(statistics.median(times), 2),
        "rows": root.get("Actual Rows", 0),
        "plan": root["Node Type"],
        "nodes": nodes,
        "indexes": sorted(set(indexes)),
        "buffers": root.get("Shared Hit Blocks", 0) + root.get("Shared Read Blocks", 0),
        "warnings": big,
    }


class World:
    def __init__(self) -> None:
        # queued tasks stay in this process: no worker runs, and nothing is ever sent
        celery_app.conf.update(broker_url="memory://", result_backend="cache+memory://")
        self.app = create_app()
        self.redis = fakeredis.FakeAsyncRedis(server=fakeredis.FakeServer(), decode_responses=True)
        set_redis(self.redis)

    async def signed_in(self, who: str, visitor: int) -> httpx.AsyncClient:
        transport = httpx.ASGITransport(app=self.app, raise_app_exceptions=False)
        http = httpx.AsyncClient(transport=transport, base_url="http://test", timeout=600)
        http.headers["X-Forwarded-For"] = f"12.1.{visitor}.1"
        r = await http.post(f"{V}/auth/login", json={"identifier": who, "password": PASSWORD})
        if r.status_code != 200:
            raise SystemExit(f"login failed: {r.status_code} {r.text[:200]}")
        http.headers["X-CSRF-Token"] = http.cookies["freya_csrf"]
        return http

    async def admin(self) -> None:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            users = build_users_service(session)
            if await users.get_by_phone(ADMIN_PHONE) is None:
                await users.create_user(
                    name="Scale Admin",
                    phone=ADMIN_PHONE,
                    email=None,
                    password=PASSWORD,
                    phone_verified=True,
                    roles=[Role.ADMIN],
                )
                await session.commit()


async def facts() -> dict[str, Any]:
    async with engine.connect() as conn:

        async def one(sql: str, **values: Any) -> Any:
            return await conn.scalar(text(sql), values)

        return {
            # the shopper and the shop with the most orders
            "buyer": await one(
                "SELECT u.phone FROM orders o JOIN users u ON u.id = o.user_id "
                "WHERE u.phone LIKE '+88015%' GROUP BY u.phone ORDER BY count(*) DESC, 1 LIMIT 1"
            ),
            "product": await one(
                "SELECT product_id FROM reviews GROUP BY product_id ORDER BY count(*) DESC, 1 "
                "LIMIT 1"
            ),
            "category": await one(
                "SELECT c.slug FROM categories c JOIN products p ON p.category_id = c.id "
                "GROUP BY c.slug ORDER BY count(*) DESC, 1 LIMIT 1"
            ),
            "address": await one("SELECT id FROM addresses WHERE user_id = :u", u=ident("user", 7)),
        }


def operations(
    world: World, found: dict[str, Any], slug: str, buyer: httpx.AsyncClient,
    shopper: httpx.AsyncClient, seller: httpx.AsyncClient, admin: httpx.AsyncClient,
    number: str,
) -> list[tuple[str, Call, Call | None]]:  # fmt: skip
    """(name, the call that is measured, what to do before it)."""

    def get(http: httpx.AsyncClient, path: str, **params: Any) -> Call:
        return lambda: http.get(V + path, params=params or None)

    variant = str(ident("variant", 4001 * 4))
    address = {"address_id": str(found["address"])}

    async def fill_cart() -> httpx.Response:
        await shopper.delete(f"{V}/cart")
        return await shopper.post(f"{V}/cart/items", json={"variant_id": variant, "qty": 1})

    quoted: dict[str, Any] = {}

    async def quote() -> httpx.Response:
        r = await shopper.post(f"{V}/checkout/quote", json=address)
        quoted.update(r.json())
        return r

    async def ready_to_place() -> httpx.Response:
        await fill_cart()
        return await quote()

    async def place() -> httpx.Response:
        return await shopper.post(
            f"{V}/checkout/place",
            json={**address, "expected_total_poisha": quoted["total_poisha"]},
            headers={"Idempotency-Key": str(uuid.uuid4())},
        )

    month = {"from": str((NOW - timedelta(days=30)).date()), "to": str(NOW.date())}
    quarter = {"from": str((NOW - timedelta(days=90)).date()), "to": str(NOW.date())}
    product = found["product"]
    return [
        ("home page", get(shopper, "/home"), None),
        ("category tree", get(shopper, "/categories"), None),
        ("category list", get(shopper, "/products", category=found["category"], sort="popular"), None),
        ("search filters", get(shopper, "/products", min_price=50000, max_price=200000, rating=4, sort="price_asc"), None),
        ("shop page", get(shopper, "/products", seller="scale-shop-0", sort="newest"), None),
        ("search words", get(shopper, "/search", q="cotton shirt"), None),
        ("product page", get(shopper, f"/products/{slug}"), None),
        ("product reviews", get(shopper, f"/products/{product}/reviews"), None),
        ("related products", get(shopper, f"/products/{product}/related"), None),
        ("cart", get(shopper, "/cart"), fill_cart),
        ("checkout quote", quote, fill_cart),
        ("place order", place, ready_to_place),
        ("my orders", get(buyer, "/orders"), None),
        ("order detail", get(buyer, f"/orders/{number}"), None),
        ("seller order list", get(seller, "/seller/orders", status="delivered"), None),
        ("seller stats", get(seller, "/seller/stats"), None),
        ("ledger balance", get(seller, "/seller/balance"), None),
        ("seller ledger", get(seller, "/seller/ledger"), None),
        ("seller products", get(seller, "/seller/products"), None),
        ("admin orders", get(admin, "/admin/orders", status="delivered"), None),
        ("admin order search", get(admin, "/admin/orders", q=number), None),
        ("admin order phone search", get(admin, "/admin/orders", q=phone(70000)[3:]), None),
        ("admin user phone search", get(admin, "/admin/users", q=phone(70000)[3:]), None),
        ("admin user search", get(admin, "/admin/users", q="Rahim Ahmed"), None),
        ("admin product search", get(admin, "/admin/products", q="Cotton Shirt"), None),
        ("admin payments", get(admin, "/admin/payments", status="paid"), None),
        ("admin payouts", get(admin, "/admin/payouts"), None),
        ("admin audit log", get(admin, "/admin/audit-logs", action="order.status"), None),
        ("admin report summary", get(admin, "/admin/reports/summary", **month), None),
        ("admin report 3 months", get(admin, "/admin/reports/summary", **quarter), None),
        ("admin report ledger csv", get(admin, "/admin/reports/ledger.csv", **month), None),
        ("admin report orders csv", get(admin, "/admin/reports/orders.csv", **month), None),
        ("admin sms summary", get(admin, "/admin/sms-messages/summary"), None),
    ]  # fmt: skip


async def run(earlier: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    load_all_models()
    capture = Capture()
    engines = [engine]
    if ReadSessionLocal is not None:  # reports read through their own connection
        engines.append(ReadSessionLocal.kw["bind"])
    for one in engines:
        event.listen(one.sync_engine, "before_cursor_execute", capture.before)
        event.listen(one.sync_engine, "after_cursor_execute", capture.after)
    world = World()
    await world.admin()
    found = await facts()
    async with engine.connect() as conn:
        slug = await conn.scalar(
            text("SELECT slug FROM products WHERE id = :i"), {"i": found["product"]}
        )
    shopper = await world.signed_in(phone(7), 1)
    buyer = await world.signed_in(found["buyer"], 2)
    seller = await world.signed_in(phone(0), 3)
    admin = await world.signed_in(ADMIN_PHONE, 4)
    number = (await buyer.get(f"{V}/orders")).json()["items"][0]["number"]
    began = time.perf_counter()
    await shopper.get(f"{V}/search", params={"q": "cotton"})
    print(f"search index: first search filled it in {time.perf_counter() - began:.0f}s", flush=True)
    results: dict[str, Any] = {}
    kept: dict[str, Any] = {}
    for name, call, before in operations(world, found, slug, buyer, shopper, seller, admin, number):
        times: list[float] = []
        statements: list[tuple[float, str, Any]] = []
        status = 0
        for _ in range(3):
            await world.redis.flushdb()
            if before:
                await before()
                await world.redis.flushdb()
            capture.seen = []
            capture.on = True
            began = time.perf_counter()
            response = await call()
            times.append((time.perf_counter() - began) * 1000)
            capture.on = False
            statements, status = capture.seen, response.status_code
            if status >= 400:
                print(f"  {name}: {status} {response.text[:200]}")
                break
        entry: dict[str, Any] = {
            "status": status,
            "page_ms": round(statistics.median(times), 1),
            "statements": len(statements),
            "db_ms": round(sum(s[0] for s in statements), 1),
        }
        # an INSERT cannot be explained again with the same new id
        explainable = [s for s in statements if not s[1].lstrip().startswith("INSERT")]
        if explainable:
            slowest = max(explainable, key=lambda s: s[0])
            sql, params = earlier[name] if name in earlier else (slowest[1], slowest[2])
            kept[name] = (sql, params)
            entry["query"] = await explain(sql, params)
            entry["sql"] = " ".join(sql.split())
            # every other statement of the page that took real time, to find more to tune
            others = []
            for ms, other_sql, other_params in statements:
                if ms >= 5 and other_sql != sql and other_sql.lstrip().startswith("SELECT"):
                    plan = await explain(other_sql, other_params)
                    others.append({"sql": " ".join(other_sql.split()), **plan})
            entry["others"] = others
        results[name] = entry
        query = entry.get("query", {})
        print(
            f"{name:24} page {entry['page_ms']:>9} ms  {entry['statements']:>3} statements  "
            f"key query {query.get('ms', 0):>8} ms  {'; '.join(query.get('warnings', []))}",
            flush=True,
        )
    for http in (shopper, buyer, seller, admin):
        await http.aclose()
    for one in engines:
        await one.dispose()
    return results, kept


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure the important queries.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--same", type=Path, help="explain the statements of this earlier run")
    args = parser.parse_args()
    settings = get_settings()
    name = make_url(settings.DATABASE_URL).database or ""
    if settings.ENV != "development" or not is_throwaway(name):
        raise SystemExit(f"Refusing: run it through scripts.with_database, not on {name}")
    earlier: dict[str, Any] = {}
    if args.same:
        # the file this script wrote in an earlier run
        saved = args.same.with_suffix(".pickle").read_bytes()
        earlier = pickle.loads(saved)  # noqa: S301  # nosec B301
    results, kept = asyncio.run(run(earlier))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
    args.out.with_suffix(".pickle").write_bytes(pickle.dumps(kept))


if __name__ == "__main__":
    main()
