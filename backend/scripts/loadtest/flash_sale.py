"""500 buyers press "Place order" at the same moment for 50 pieces.

    uv run python -m scripts.loadtest.flash_sale --data loadtest.json --buyers 500 \
        --host http://127.0.0.1:8020

Every buyer first logs in, puts the item in the cart and gets a price (a few at a time); then all
of them place their order together. It passes only when exactly 50 orders are made, every other
buyer is told it is sold out, and the database shows exactly 50 pieces reserved and none oversold.
--host takes several addresses with commas between them; the buyers are spread over them evenly.

Phase: 8
"""

import argparse
import asyncio
import json
import sys
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from scripts.loadtest.prepare import check_safe

V = "/api/v1"
# made once: building one for each of 500 clients takes minutes and freezes this script
SSL_CONTEXT = httpx.create_ssl_context()
SOLD_OUT = {"out_of_stock", "sold_out", "flash_sold_out", "unavailable"}


def pick(hosts: str, number: int) -> str:
    """One of several API addresses written with commas, in turn."""
    found = hosts.split(",")
    return found[number % len(found)]


def p95(values: list[float]) -> int:
    ordered = sorted(values)
    return round(ordered[max(0, int(len(ordered) * 0.95) - 1)]) if ordered else 0


async def prepare_buyer(
    host: str, data: dict[str, Any], number: int
) -> tuple[httpx.AsyncClient, dict[str, Any], str]:
    who = data["shoppers"][number]
    http = httpx.AsyncClient(
        base_url=pick(host, number),
        timeout=120,
        verify=SSL_CONTEXT,
        # buyers wait for each other: a connection the server has since closed is not reused
        limits=httpx.Limits(keepalive_expiry=2),
        headers={"X-Forwarded-For": f"11.{number // 250}.{number % 250}.1"},
    )
    r = await http.post(
        f"{V}/auth/login", json={"identifier": who["phone"], "password": data["password"]}
    )
    r.raise_for_status()
    http.headers["X-CSRF-Token"] = http.cookies["freya_csrf"]
    r = await http.post(
        f"{V}/cart/items", json={"variant_id": data["flash"]["variant_id"], "qty": 1}
    )
    r.raise_for_status()
    ask = {"address_id": who["address_id"]}
    r = await http.post(f"{V}/checkout/quote", json=ask)
    r.raise_for_status()
    return http, {**ask, "expected_total_poisha": r.json()["total_poisha"]}, who["phone"]


async def place(http: httpx.AsyncClient, order: dict[str, Any]) -> tuple[int, str, float, int]:
    """One buyer. A dropped connection is tried again with the same Idempotency-Key, as the
    website does, so a repeat can never make a second order."""
    started = time.perf_counter()
    key = {"Idempotency-Key": str(uuid.uuid4())}
    for attempt in range(4):
        try:
            r = await http.post(f"{V}/checkout/place", json=order, headers=key)
        except httpx.TransportError as exc:
            if attempt == 3:
                return 0, type(exc).__name__, (time.perf_counter() - started) * 1000, attempt
            await asyncio.sleep(0.5)
            continue
        break
    code = "" if r.status_code == 201 else r.json().get("error", {}).get("code", "?")
    return r.status_code, code, (time.perf_counter() - started) * 1000, attempt


async def stock(url: str, variant_id: str) -> tuple[int, int, int]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            row = (
                await conn.execute(
                    text(
                        "SELECT v.stock, v.reserved, "
                        "(SELECT coalesce(sum(qty), 0) FROM order_items WHERE variant_id = v.id) "
                        "FROM product_variants v WHERE v.id = :id"
                    ),
                    {"id": uuid.UUID(variant_id)},
                )
            ).one()
        return int(row[0]), int(row[1]), int(row[2])
    finally:
        await engine.dispose()


async def run(host: str, data: dict[str, Any], buyers: int) -> bool:
    url = check_safe()
    variant = data["flash"]["variant_id"]
    items = data["flash"]["items"]
    before = await stock(url, variant)
    gate = asyncio.Semaphore(20)

    async def ready(number: int) -> tuple[httpx.AsyncClient, dict[str, Any], str]:
        async with gate:
            return await prepare_buyer(host, data, number)

    print(f"preparing {buyers} buyers ...", flush=True)
    prepared = await asyncio.gather(*(ready(n) for n in range(buyers)))
    print("all place their order now", flush=True)
    started = time.perf_counter()
    results = await asyncio.gather(*(place(http, order) for http, order, _ in prepared))
    seconds = time.perf_counter() - started
    for http, _, _ in prepared:
        await http.aclose()
    after = await stock(url, variant)

    sales = sum(1 for status, *_ in results if status == 201)
    refusals = Counter(f"{status} {code}" for status, code, *_ in results if status != 201)
    unexpected = sum(
        1
        for status, code, *_ in results
        if status != 201 and not (status == 409 and code in SOLD_OUT)
    )
    reserved_now = after[1] - before[1]
    ordered_now = after[2] - before[2]
    print(f"RESULT flash: buyers={buyers} items={items} sales={sales} seconds={seconds:.1f}")
    print(f"RESULT flash: refusals={dict(refusals)} unexpected={unexpected}")
    print(f"RESULT flash: stock={after[0]} reserved_new={reserved_now} ordered_new={ordered_now}")
    print(f"RESULT flash: p95_place_ms={p95([r[2] for r in results])}")
    print(f"RESULT flash: dropped_connections_retried={sum(r[3] for r in results)}")
    ok = (
        sales == items
        and reserved_now == items
        and ordered_now == items
        and after[1] <= after[0]
        and unexpected == 0
    )
    print("RESULT flash:", "PASS (no oversold stock)" if ok else "FAIL")
    return ok


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="http://127.0.0.1:8020")
    parser.add_argument("--data", type=Path, default=Path("loadtest.json"))
    parser.add_argument("--buyers", type=int, default=500)
    args = parser.parse_args()
    data = json.loads(args.data.read_text(encoding="utf-8"))
    sys.exit(0 if asyncio.run(run(args.host, data, args.buyers)) else 1)


if __name__ == "__main__":
    main()
