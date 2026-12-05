"""The queries the busy pages run most, with their query plans.

    uv run python -m scripts.loadtest.top_queries --data loadtest.json

For databases without pg_stat_statements. It plays a shopper's visit many times inside this
process, counts every statement the app sends, then prints EXPLAIN ANALYZE for the ten that run
most. Everything it writes is on the load test database (see prepare.py).

Phase: 8
"""

import argparse
import asyncio
import json
import re
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import event

from app.core.database import engine
from app.core.redis import get_redis
from app.main import create_app
from scripts.loadtest.prepare import check_safe

V = "/api/v1"
VISITS = 30


async def visit(http: httpx.AsyncClient, data: dict[str, Any], n: int) -> None:
    """Browse, search, look at a product, add it, check out, look at the order."""
    await http.get(f"{V}/home")
    await http.get(f"{V}/categories")
    await http.get(f"{V}/products", params={"sort": "popular", "limit": 20})
    slug = data["products"][n % len(data["products"])]
    product = (await http.get(f"{V}/products/{slug}")).json()
    await http.get(f"{V}/products/{product['id']}/reviews")
    await http.get(f"{V}/products/{product['id']}/questions")
    await http.get(f"{V}/products/{product['id']}/related")
    await http.get(f"{V}/search", params={"q": data["search_words"][n % 20]})
    await http.get(f"{V}/me")
    variant = data["variants"][n % len(data["variants"])]
    await http.post(f"{V}/cart/items", json={"variant_id": variant, "qty": 1})
    await http.get(f"{V}/cart")
    who = data["shoppers"][-1 - n]
    ask = {"address_id": who["address_id"]}
    quote = (await http.post(f"{V}/checkout/quote", json=ask)).json()
    if quote.get("can_place"):
        await http.post(
            f"{V}/checkout/place",
            json={**ask, "expected_total_poisha": quote["total_poisha"]},
            headers={"Idempotency-Key": str(uuid.uuid4())},
        )
    await http.get(f"{V}/orders")


async def run(data: dict[str, Any]) -> None:
    check_safe()
    await get_redis().flushdb()  # only rate limits and caches; a load test Redis
    seen: dict[str, dict[str, Any]] = {}

    def before(
        conn: Any, cursor: Any, statement: str, params: Any, context: Any, many: bool
    ) -> None:
        context._started = time.perf_counter()

    def after(
        conn: Any, cursor: Any, statement: str, params: Any, context: Any, many: bool
    ) -> None:
        shape = re.sub(
            r"\$\d+(::[A-Za-z_ ]+(\[\])?)?(, \$\d+(::[A-Za-z_ ]+(\[\])?)?)+", "$list", statement
        )
        entry = seen.setdefault(shape, {"calls": 0, "ms": 0.0, "sql": statement, "params": params})
        entry["calls"] += 1
        entry["ms"] += (time.perf_counter() - context._started) * 1000

    event.listen(engine.sync_engine, "before_cursor_execute", before)
    event.listen(engine.sync_engine, "after_cursor_execute", after)
    app = create_app()
    for n in range(VISITS):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            http.headers["X-Forwarded-For"] = f"12.0.{n}.1"
            who = data["shoppers"][-1 - n]
            r = await http.post(
                f"{V}/auth/login", json={"identifier": who["phone"], "password": data["password"]}
            )
            r.raise_for_status()
            http.headers["X-CSRF-Token"] = http.cookies["freya_csrf"]
            # without the page cache, so that browsing queries are counted every time
            await get_redis().flushdb()
            await visit(http, data, n)
    event.remove(engine.sync_engine, "before_cursor_execute", before)
    event.remove(engine.sync_engine, "after_cursor_execute", after)

    reads = [e for e in seen.values() if e["sql"].lstrip().upper().startswith("SELECT")]
    top = sorted(reads, key=lambda e: -e["calls"])[:10]
    print(f"{len(seen)} different statements in {VISITS} visits. The ten run most:")
    async with engine.connect() as conn:
        for i, entry in enumerate(top, 1):
            plan = (
                (await conn.exec_driver_sql("EXPLAIN (ANALYZE) " + entry["sql"], entry["params"]))
                .scalars()
                .all()
            )
            await conn.rollback()
            flat = " ".join(entry["sql"].split())
            where = flat[flat.find(" FROM ") : flat.find(" FROM ") + 230]
            print(f"\n#{i} calls={entry['calls']} avg_ms={entry['ms'] / entry['calls']:.2f}{where}")
            for line in plan:
                if re.search(r"Scan|Execution Time|Rows Removed|Sort Method", line):
                    print("    " + line.strip())
    await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("loadtest.json"))
    args = parser.parse_args()
    asyncio.run(run(json.loads(args.data.read_text(encoding="utf-8"))))


if __name__ == "__main__":
    main()
