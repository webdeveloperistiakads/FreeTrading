"""Many orders for a few popular items at once, with payouts and refunds running beside them.

    uv run python -m scripts.with_database freya_scale -- uv run python -m scripts.db_concurrency

On a throwaway database filled by scripts.db_seed_scale. The requests go through the application
(its transactions, locks and error answers) inside this process, on up to 60 database
connections. A "busy, try again" answer is tried again with the same Idempotency-Key, as a client
would. It then reads the database and passes only if:

- exactly the expected number of orders was made (120 buyers want one piece each of two items that
  have 60 pieces; 80 want one of four items that have 10 each: 100 sales);
- no stock or reservation is negative or over the stock;
- 5 payout runs at once made at most one payout per shop, each with one ledger line;
- 3 refunds asked at once for each of 30 order lines made one refund each, charged once;
- the ledger lines of both add up to the payouts and refunds; no request is left unanswered.

Phase: D3
"""

import os

# before the application reads its settings: more connections, so that requests really overlap
os.environ["DB_POOL_SIZE"] = "40"
os.environ["DB_MAX_OVERFLOW"] = "20"

import asyncio
import random
import sys
import time
import uuid
from collections import Counter
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.database import engine
from scripts.db_queries import ADMIN_PHONE, World
from scripts.db_seed_scale import ident, phone
from scripts.with_database import is_throwaway

V = "/api/v1"
PAIR_BUYERS, PAIR_STOCK = 120, 60
SINGLE_BUYERS, SINGLES, SINGLE_STOCK = 80, 4, 10
EXPECTED = PAIR_STOCK + SINGLES * SINGLE_STOCK
REFUND_LINES, ASKS_PER_LINE = 30, 3
PAYOUT_RUNS = 5
TRIES = 8

answers: Counter[str] = Counter()
retries: Counter[str] = Counter()


def code_of(response: httpx.Response) -> str:
    if response.status_code < 400:
        return str(response.status_code)
    try:
        return f"{response.status_code} {response.json()['error']['code']}"
    except (ValueError, KeyError, TypeError):
        return str(response.status_code)


async def send(http: httpx.AsyncClient, kind: str, path: str, **kw: Any) -> httpx.Response:
    """POST, trying again while the database says it is busy."""
    for attempt in range(TRIES):
        response = await http.post(V + path, **kw)
        busy = response.status_code == 503 or code_of(response).endswith("in_progress")
        if not busy or attempt == TRIES - 1:
            break
        retries[f"{kind}: {code_of(response)}"] += 1
        await asyncio.sleep(random.uniform(0.2, 1.0) * (attempt + 1))  # noqa: S311  # nosec B311
    answers[f"{kind}: {code_of(response)}"] += 1
    return response


async def rows(sql: str, **values: Any) -> list[Any]:
    async with engine.connect() as conn:
        return list((await conn.execute(text(sql), values)).all())


async def change(sql: str, **values: Any) -> None:
    async with engine.begin() as conn:
        await conn.execute(text(sql), values)


async def hot_variants(count: int) -> list[uuid.UUID]:
    found = await rows(
        "SELECT v.id FROM product_variants v JOIN products p ON p.id = v.product_id "
        "JOIN sellers s ON s.id = p.seller_id "
        "WHERE p.status = 'active' AND p.deleted_at IS NULL AND NOT p.is_medicine "
        "AND NOT p.needs_prescription AND v.is_active AND s.status = 'active' "
        "AND p.slug LIKE 'scale-product-%' AND NOT EXISTS "
        "(SELECT 1 FROM flash_sale_items f WHERE f.variant_id = v.id) "
        "ORDER BY random() LIMIT :n",
        n=count,
    )
    return [r[0] for r in found]


async def run() -> bool:
    world = World()
    await world.admin()
    today = datetime.now(ZoneInfo(get_settings().TIMEZONE)).date()
    variants = await hot_variants(2 + SINGLES)
    pair, singles = variants[:2], variants[2:]
    stocked = {v: PAIR_STOCK for v in pair} | {v: SINGLE_STOCK for v in singles}
    for variant, count in stocked.items():
        await change(
            "UPDATE product_variants SET stock = reserved + :n WHERE id = :v", n=count, v=variant
        )
    before = {
        r[0]: (r[1], r[2])
        for r in await rows(
            "SELECT id, stock, reserved FROM product_variants WHERE id = ANY(:ids)", ids=variants
        )
    }

    # buyers: signed in, with a cart and a price, a few at a time
    gate = asyncio.Semaphore(10)
    total = PAIR_BUYERS + SINGLE_BUYERS
    first = random.randrange(1_000, 60_000)  # noqa: S311  # nosec B311 (other buyers each run)

    async def buyer(n: int) -> tuple[httpx.AsyncClient, dict[str, Any]]:
        async with gate:
            user = first + n
            http = await world.signed_in(phone(user), 1000 + n)
            http.headers["X-Forwarded-For"] = f"13.{n // 250}.{n % 250}.1"
            await http.delete(f"{V}/cart")
            if n < PAIR_BUYERS:
                # half add X first, half Y first: locks taken in cart order would deadlock
                wanted = pair if n % 2 else pair[::-1]
            else:
                wanted = [singles[n % SINGLES]]
            for variant in wanted:
                r = await http.post(f"{V}/cart/items", json={"variant_id": str(variant), "qty": 1})
                r.raise_for_status()
            address = {"address_id": str(ident("address", user))}
            quote = await http.post(f"{V}/checkout/quote", json=address)
            quote.raise_for_status()
            return http, {**address, "expected_total_poisha": quote.json()["total_poisha"]}

    print(f"preparing {total} buyers ...", flush=True)
    buyers = await asyncio.gather(*(buyer(n) for n in range(total)))

    # money to pay out, and delivered lines to refund
    shops = [
        r[0]
        for r in await rows(
            "SELECT s.id FROM sellers s WHERE s.status = 'active' AND EXISTS (SELECT 1 FROM "
            "seller_payout_accounts a WHERE a.seller_id = s.id AND a.verified_at IS NOT NULL) "
            "ORDER BY s.slug LIMIT 100"
        )
    ]
    for shop in shops:
        await change(
            "INSERT INTO seller_ledger_entries (id, seller_id, type, amount_poisha, available_at, "
            "ref) VALUES (gen_random_uuid(), :s, 'adjustment', 500000000, now(), :ref)",
            s=shop,
            ref=f"concurrency:{uuid.uuid4()}",
        )
    # a payout run made earlier today would leave nothing to compete for
    await change(
        "UPDATE payouts SET run_date = DATE '1900-01-01' + (random() * 30000)::int "
        "WHERE run_date = :d",
        d=today,
    )
    lines = await rows(
        "SELECT DISTINCT ON (o.id) s.number, i.id, i.qty, i.line_total_poisha, s.seller_id "
        "FROM order_items i JOIN seller_orders s ON s.id = i.seller_order_id "
        "JOIN orders o ON o.id = s.order_id "
        "WHERE s.status = 'delivered' AND o.payment_method = 'cod' AND NOT EXISTS "
        "(SELECT 1 FROM refunds r WHERE r.order_id = o.id) AND s.seller_id = ANY(:shops) "
        "ORDER BY o.id DESC, i.id LIMIT :n",
        shops=shops,
        n=REFUND_LINES,
    )
    started_at = (await rows("SELECT clock_timestamp()"))[0][0]
    deadlocks_before = (
        await rows("SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()")
    )[0][0]

    admin = await world.signed_in(ADMIN_PHONE, 9)

    async def place(n: int) -> None:
        http, order = buyers[n]
        await send(
            http,
            "place",
            "/checkout/place",
            json=order,
            headers={"Idempotency-Key": str(uuid.uuid4())},
        )

    async def refund(line: Any) -> None:
        number, item, qty, amount, _ = line
        body = {
            "seller_order_number": number,
            "order_item_id": str(item),
            "qty": qty,
            "amount_poisha": amount,
            "method": "cash",
            "reason": "concurrency test",
            "item_returned": True,
        }
        made = await asyncio.gather(
            *(
                send(
                    admin,
                    "refund",
                    "/admin/refunds",
                    json=body,
                    headers={"Idempotency-Key": str(uuid.uuid4())},
                )
                for _ in range(ASKS_PER_LINE)
            )
        )
        for response in made:
            if response.status_code == 201:
                path = f"/admin/refunds/{response.json()['id']}/process"
                # twice at once: it must be charged once
                await asyncio.gather(
                    *(
                        send(admin, "process", path, json={"reference": "CONCURRENCY"})
                        for _ in range(2)
                    )
                )

    print("everything at once", flush=True)
    began = time.perf_counter()
    await asyncio.gather(
        *(place(n) for n in range(total)),
        *(send(admin, "payout run", "/admin/payouts/run") for _ in range(PAYOUT_RUNS)),
        *(refund(line) for line in lines),
    )
    seconds = time.perf_counter() - began

    # ------------------------------------------------------------------ what the database says
    checks: dict[str, bool] = {}
    sales = answers["place: 201"]
    after = await rows(
        "SELECT v.id, v.stock, v.reserved, (SELECT coalesce(sum(i.qty), 0) FROM order_items i "
        "WHERE i.variant_id = v.id AND i.created_at >= :since) "
        "FROM product_variants v WHERE v.id = ANY(:ids)",
        ids=variants,
        since=started_at,
    )
    ordered = {r[0]: int(r[3]) for r in after}
    checks[f"sales are exactly {EXPECTED}"] = sales == EXPECTED
    checks["every item sold exactly its stock"] = ordered == stocked
    checks["reserved grew by what was sold"] = all(
        r[2] - before[r[0]][1] == ordered[r[0]] for r in after
    )
    bad = (
        await rows(
            "SELECT count(*) FROM product_variants "
            "WHERE stock < 0 OR reserved < 0 OR reserved > stock"
        )
    )[0][0]
    checks["no stock negative or oversold"] = bad == 0
    checks["every refusal is 'out of stock'"] = answers["place: 409 out_of_stock"] == total - sales
    payout = (
        await rows(
            "SELECT count(*), count(DISTINCT p.seller_id), coalesce(sum(p.amount_poisha), 0), "
            "coalesce(sum(l.amount_poisha), 0), count(l.id) FROM payouts p "
            "LEFT JOIN seller_ledger_entries l ON l.ref = 'payout:' || p.id "
            "WHERE p.run_date = :d",
            d=today,
        )
    )[0]
    checks["one payout per shop"] = payout[0] == payout[1] and payout[0] >= len(shops)
    checks["each payout has one ledger line and they add up"] = (
        payout[4] == payout[0] and payout[3] == -payout[2]
    )
    refund_sum = (
        await rows(
            "SELECT count(*), count(DISTINCT order_item_id), coalesce(sum(amount_poisha), 0), "
            "count(*) FILTER (WHERE status = 'processed') FROM refunds WHERE created_at >= :since",
            since=started_at,
        )
    )[0]
    charged = (
        await rows(
            "SELECT count(*), coalesce(sum(amount_poisha), 0) FROM seller_ledger_entries "
            "WHERE type = 'refund' AND created_at >= :since",
            since=started_at,
        )
    )[0]
    checks["one refund for each line"] = (
        refund_sum[0] == refund_sum[1] == refund_sum[3] == len(lines) == REFUND_LINES
    )
    checks["each refund charged once and they add up"] = (
        charged[0] == refund_sum[0] and charged[1] == -refund_sum[2]
    )
    deadlocks = (
        await rows("SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()")
    )[0][0] - deadlocks_before
    unresolved = sum(n for key, n in answers.items() if key.split(": ")[1].startswith("5"))
    checks["no request left with a server error"] = unresolved == 0

    print(f"RESULT seconds={seconds:.1f} orders={total} sales={sales} payouts={payout[0]} "
          f"refunds={refund_sum[0]} deadlocks={deadlocks}")  # fmt: skip
    for key, n in sorted(answers.items()):
        print(f"RESULT answer {key} x{n}")
    for key, n in sorted(retries.items()):
        print(f"RESULT retried {key} x{n}")
    for name, ok in checks.items():
        print(f"RESULT {'PASS' if ok else 'FAIL'} {name}")
    for http, _ in buyers:
        await http.aclose()
    await admin.aclose()
    await engine.dispose()
    return all(checks.values())


def main() -> None:
    settings = get_settings()
    name = make_url(settings.DATABASE_URL).database or ""
    if settings.ENV != "development" or not is_throwaway(name):
        raise SystemExit(f"Refusing: run it through scripts.with_database, not on {name}")
    sys.exit(0 if asyncio.run(run()) else 1)


if __name__ == "__main__":
    main()
