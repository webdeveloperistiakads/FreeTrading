"""Fill a THROWAWAY database with a realistic amount of data, for performance tests.

    uv run python -m scripts.db_roles --database freya_scale --no-write-env
    uv run python -m scripts.with_database freya_scale -- uv run alembic upgrade head
    uv run python -m scripts.with_database freya_scale -- uv run python -m scripts.import_locations
    uv run python -m scripts.with_database freya_scale -- uv run python -m scripts.seed
    uv run python -m scripts.with_database freya_scale -- \
        uv run python -m scripts.db_seed_scale --preset medium

It refuses a database whose name has neither "scale" nor "load", and any ENV but development.
Rows go in with COPY, in chunks, each with its own transaction: a stopped run continues where it
was (progress is kept in the table scale.progress). The random seed is fixed, so two runs make the
same data. Nothing is ever sent: no message is queued, SMS log rows are written as already sent
by the fake provider, and no provider or search server is called.

Any number can be changed, for example --orders 50000.

Phase: D2
"""

import argparse
import asyncio
import hashlib
import json
import random
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, fields, replace
from datetime import UTC, datetime, timedelta
from typing import Any

import asyncpg
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.partitions import (
    MONTHS_AHEAD,
    TABLES,
    create_partition_sql,
    months,
    name_of,
    this_month,
)
from app.core.security import hash_password
from scripts.with_database import is_throwaway


@dataclass(frozen=True)
class Sizes:
    users: int
    sellers: int
    products: int
    orders: int
    events: int
    ledger: int
    reviews: int
    audit: int
    sms: int


PRESETS = {
    "small": Sizes(2_000, 50, 1_000, 6_000, 20_000, 4_000, 2_000, 10_000, 2_000),
    "medium": Sizes(100_000, 500, 50_000, 300_000, 1_000_000, 200_000, 100_000, 500_000, 100_000),
    "large": Sizes(
        300_000, 1_500, 150_000, 1_000_000, 3_500_000, 700_000, 300_000, 1_500_000, 300_000
    ),
}
PASSWORD = "load-test-password-1"  # noqa: S105 (a throwaway database)  # nosec B105
CHUNK = 20_000
NOW = datetime.now(UTC).replace(microsecond=0)
YEAR = timedelta(days=365)

ADJECTIVES = (
    "Classic Premium Compact Wireless Portable Cotton Leather Organic Smart Digital Ultra Soft "
    "Heavy Light Foldable Rechargeable Stainless Bamboo Ceramic Waterproof Slim Deluxe Daily "
    "Travel Kitchen Office Outdoor Handmade Silk Denim"
).split()
NOUNS = (
    "Shirt Saree Panjabi Sneaker Backpack Headphone Earbuds Charger Blender Kettle Lamp Chair "
    "Watch Wallet Notebook Bottle Pillow Towel Cooker Fan Speaker Keyboard Mouse Camera Phone "
    "Cover Serum Cream Shampoo Rice Honey Tea Toy Puzzle Cricket Football Umbrella Sandal "
    "Jacket Trimmer"
).split()
VARIANTS = ("Standard", "Small", "Medium", "Large", "Black", "Blue", "Red")
FIRST = "Rahim Karim Nasima Sultana Tanvir Farhana Jamal Rumana Sabbir Mitu Arif Shila".split()
LAST = "Ahmed Hossain Akter Rahman Islam Chowdhury Sarker Khan Begum Das".split()
# newest orders are still open; older ones are finished
CHAIN = ("pending", "confirmed", "packed", "handed_to_courier", "out_for_delivery", "delivered")
ACTIONS = (
    ("product.update", "product", "seller_owner"),
    ("product.approve", "product", "admin"),
    ("order.status", "seller_order", "seller_owner"),
    ("seller.review", "seller", "admin"),
    ("payout.process", "payout", "admin"),
    ("user.block", "user", "admin"),
    ("settings.update", "setting", "super_admin"),
    ("return.decide", "return_request", "support"),
)
TEMPLATES = ("otp", "order_placed", "order_shipped", "order_delivered", "return_update")


def ident(kind: str, number: int) -> uuid.UUID:
    """The same id for the same row in every run: later stages need no lookups."""
    return uuid.UUID(bytes=hashlib.md5(f"scale:{kind}:{number}".encode()).digest(), version=4)  # noqa: S324  # nosec B324


def rng(*parts: Any) -> random.Random:
    return random.Random(":".join(str(p) for p in parts))  # noqa: S311  # nosec B311


def moment(number: int, total: int) -> datetime:
    """Row `number` of `total`, spread evenly over the last year, oldest first."""
    return NOW - YEAR + YEAR * ((number + 1) / (total + 1))


def phone(number: int) -> str:
    return f"+88015{number:08d}"


def price(product: int, variant: int) -> int:
    r = rng("price", product)
    return (r.randrange(10, 500) * 10 + variant * 5) * 100


def variant_count(product: int) -> int:
    return (1, 2, 2, 3)[product % 4]


def seller_of(product: int, sizes: Sizes) -> int:
    # a few big shops, many small ones
    return int(sizes.sellers * rng("shop", product).random() ** 2)


class Loader:
    def __init__(self, conn: asyncpg.Connection, sizes: Sizes) -> None:
        self.conn = conn
        self.sizes = sizes
        self.places: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID, str, str, str]] = []
        self.categories: list[uuid.UUID] = []
        self.brands: list[uuid.UUID] = []
        self.password = hash_password(PASSWORD)

    async def prepare(self) -> None:
        await self.conn.set_type_codec(
            "jsonb",
            schema="pg_catalog",
            format="binary",
            encoder=lambda value: b"\x01" + json.dumps(value).encode(),
            decoder=lambda data: json.loads(data[1:]),
        )
        await self.conn.execute(
            "CREATE SCHEMA IF NOT EXISTS scale; CREATE TABLE IF NOT EXISTS scale.progress "
            "(stage text PRIMARY KEY, done int NOT NULL)"
        )
        self.places = [
            tuple(r)
            for r in await self.conn.fetch(
                "SELECT d.division_id, d.id, u.id, dv.name_en, d.name_en, u.name_en "
                "FROM districts d JOIN upazilas u ON u.district_id = d.id "
                "JOIN divisions dv ON dv.id = d.division_id ORDER BY d.name_en, u.name_en"
            )
        ]
        self.categories = [
            r[0]
            for r in await self.conn.fetch(
                "SELECT id FROM categories WHERE parent_id IS NOT NULL AND is_active ORDER BY slug"
            )
        ]
        self.brands = [r[0] for r in await self.conn.fetch("SELECT id FROM brands ORDER BY slug")]
        if not self.places or not self.categories:
            raise SystemExit("Run scripts.import_locations and scripts.seed first.")

    async def past_months(self) -> None:
        """The data is spread over the last year: give each monthly table those months, so the
        rows do not all wait in the default partition."""
        now = this_month()
        for table in TABLES:
            split = await self.conn.fetchval(
                "SELECT relkind = 'p' FROM pg_class WHERE oid = to_regclass('public.' || $1)",
                table,
            )
            if not split:
                continue
            for month in months(now.plus(-12), now.plus(MONTHS_AHEAD)):
                name = name_of(table, month)
                if not await self.conn.fetchval("SELECT to_regclass('public.' || $1)::text", name):
                    await self.conn.execute(create_partition_sql(table, month))

    async def copy(self, table: str, columns: str, rows: list[tuple[Any, ...]]) -> None:
        if rows:
            await self.conn.copy_records_to_table(table, records=rows, columns=columns.split())

    async def stage(
        self, name: str, total: int, fill: Callable[[int, int], Awaitable[None]], chunk: int = CHUNK
    ) -> None:
        done = await self.conn.fetchval("SELECT done FROM scale.progress WHERE stage = $1", name)
        start = done or 0
        began = time.perf_counter()
        while start < total:
            end = min(start + chunk, total)
            async with self.conn.transaction():
                await fill(start, end)
                await self.conn.execute(
                    "INSERT INTO scale.progress VALUES ($1, $2) "
                    "ON CONFLICT (stage) DO UPDATE SET done = excluded.done",
                    name,
                    end,
                )
            start = end
        print(f"{name}: {total:,} ({time.perf_counter() - began:.1f}s)", flush=True)

    # people
    async def users(self, start: int, end: int) -> None:
        users, roles, addresses = [], [], []
        for n in range(start, end):
            r = rng("user", n)
            name = f"{r.choice(FIRST)} {r.choice(LAST)}"
            made = moment(n, self.sizes.users)
            user = ident("user", n)
            users.append((user, name, phone(n), self.password, made, "active", made, made))
            roles.append((user, "customer", made, made))
            if n < self.sizes.sellers:
                roles.append((user, "seller_owner", made, made))
            division, district, upazila, _, _, area = self.places[n % len(self.places)]
            addresses.append(
                (ident("address", n), user, "Home", name, phone(n), division, district, upazila,
                 area, f"House {n % 200 + 1}, Road {n % 30 + 1}", True, made, made)
            )  # fmt: skip
        await self.copy(
            "users",
            "id name phone password_hash phone_verified_at status created_at updated_at",
            users,
        )
        await self.copy("user_roles", "user_id role created_at updated_at", roles)
        await self.copy(
            "addresses",
            "id user_id label recipient_name phone division_id district_id upazila_id area "
            "address_line is_default created_at updated_at",
            addresses,
        )

    async def shops(self, start: int, end: int) -> None:
        sellers, members, accounts = [], [], []
        for n in range(start, end):
            r = rng("seller", n)
            made = NOW - YEAR
            name = f"{r.choice(ADJECTIVES)} {r.choice(NOUNS)} House {n}"
            status = "in_review" if n % 25 == 24 else "active"
            sellers.append(
                (ident("seller", n), name, f"scale-shop-{n}", self.places[n % len(self.places)][4],
                 True, True, ident("user", n), status, 1000, made, made)
            )  # fmt: skip
            members.append(
                (ident("member", n), ident("seller", n), ident("user", n), "owner", made, made)
            )
            accounts.append(
                (ident("account", n), ident("seller", n), "bkash", name, phone(n), True, made,
                 made, made)
            )  # fmt: skip
        await self.copy(
            "sellers",
            "id name slug district verified is_active owner_user_id status commission_bps "
            "created_at updated_at",
            sellers,
        )
        await self.copy(
            "seller_members", "id seller_id user_id role created_at updated_at", members
        )
        await self.copy(
            "seller_payout_accounts",
            "id seller_id type account_name account_number is_default verified_at created_at "
            "updated_at",
            accounts,
        )

    # the catalogue
    async def products(self, start: int, end: int) -> None:
        products, variants, images, details = [], [], [], []
        for n in range(start, end):
            r = rng("product", n)
            name = f"{r.choice(ADJECTIVES)} {r.choice(ADJECTIVES)} {r.choice(NOUNS)} {n}"
            made = moment(n, self.sizes.products)
            status = "active" if n % 20 else ("pending_review" if n % 40 else "draft")
            product = ident("product", n)
            rated = r.randrange(0, 200) if r.random() < 0.6 else 0
            products.append(
                (product, ident("seller", seller_of(n, self.sizes)),
                 self.categories[int(len(self.categories) * r.random() ** 1.5)],
                 r.choice(self.brands) if self.brands and r.random() < 0.7 else None,
                 name, f"scale-product-{n}", f"<p>{name}. {r.choice(ADJECTIVES)} quality.</p>",
                 status, price(n, 0), int(r.paretovariate(1.2) * 3) - 3, rated,
                 r.randrange(7, 15), made, made)
            )  # fmt: skip
            for v in range(variant_count(n)):
                variants.append(
                    (ident("variant", n * 4 + v), product, f"SCALE-{n}-{v}", VARIANTS[v], price(n, v),
                     r.randrange(0, 500), 300, v, True, made, made)
                )  # fmt: skip
            for i in range(2):
                images.append(
                    (ident("image", n * 2 + i), product, f"images/products/scale-{n}-{i}.jpg",
                     name, i, made, made)
                )  # fmt: skip
            details.append(
                (ident("attribute", n), product, "Material", r.choice(ADJECTIVES), 0, made, made)
            )
        await self.copy(
            "products",
            "id seller_id category_id brand_id name slug description status min_price_poisha "
            "sold_count rating_count return_days created_at updated_at",
            products,
        )
        await self.conn.execute(
            "UPDATE products SET rating_avg = 3 + (rating_count % 21) / 10.0 "
            "WHERE rating_count > 0 AND rating_avg = 0 AND slug LIKE 'scale-product-%'"
        )
        await self.copy(
            "product_variants",
            "id product_id sku name price_poisha stock weight_grams sort_order is_active "
            "created_at updated_at",
            variants,
        )
        await self.copy(
            "product_images", "id product_id key alt sort_order created_at updated_at", images
        )
        await self.copy(
            "product_attributes",
            "id product_id name value sort_order created_at updated_at",
            details,
        )

    # orders with their parcels, items, history, payments, invoices and money
    async def orders(self, start: int, end: int) -> None:
        sizes = self.sizes
        orders, parcels, items, payments, invoices, ledger = [], [], [], [], [], []
        events: list[tuple[Any, ...]] = []
        parcels_expected = sizes.orders * 1.25
        events_each = sizes.events / parcels_expected
        # three ledger rows per delivered parcel that has them
        ledger_share = min(1.0, sizes.ledger / (parcels_expected * 0.82 * 3))
        for n in range(start, end):
            r = rng("order", n)
            placed = moment(n, sizes.orders)
            age = NOW - placed
            buyer = int(sizes.users * r.random() ** 1.3)
            division, _, _, division_name, district_name, area = self.places[
                buyer % len(self.places)
            ]
            order = ident("order", n)
            zone = "inside_dhaka" if district_name == "Dhaka" else "outside_dhaka"
            fee = 6000 if zone == "inside_dhaka" else 12000
            method = r.choices(("cod", "bkash", "nagad"), (80, 14, 6))[0]
            subtotal = delivery = 0
            statuses: list[str] = []
            for p in range(2 if r.random() < 0.25 else 1):
                parcel = ident("parcel", n * 2 + p)
                if age < timedelta(days=5):
                    status = r.choice(CHAIN)
                else:
                    status = r.choices(
                        ("delivered", "cancelled", "returned_to_seller", "delivery_failed"),
                        (85, 9, 4, 2),
                    )[0]
                statuses.append(status)
                product = int(sizes.products * r.random() ** 2)
                if product % 20 == 0:  # only products that are on sale
                    product += 1
                product = min(product, sizes.products - 1)
                shop = seller_of(product, sizes)
                lines = r.choices((1, 2, 3), (60, 28, 12))[0]
                total = 0
                for line in range(lines):
                    v = r.randrange(variant_count(product))
                    qty = 1 if r.random() < 0.85 else r.randrange(2, 5)
                    unit = price(product, v)
                    total += unit * qty
                    items.append(
                        (ident("item", n * 6 + p * 3 + line), parcel, ident("product", product),
                         ident("variant", product * 4 + v), f"Scale product {product}",
                         f"scale-product-{product}", VARIANTS[v], f"SCALE-{product}-{v}", unit,
                         unit, qty, unit * qty, 7, False, placed, placed)
                    )  # fmt: skip
                commission = total // 10
                done = placed + timedelta(days=r.randrange(1, 5))
                delivered = status == "delivered"
                parcels.append(
                    (parcel, order, ident("seller", shop), f"FS-{n:08d}-{'AB'[p]}", status, total,
                     fee, commission, 1000, total + fee if delivered and method == "cod" else None,
                     done if delivered and method == "cod" else None, placed, min(done, NOW))
                )  # fmt: skip
                subtotal += total
                delivery += fee
                self._history(events, r, n * 2 + p, parcel, status, placed, events_each)
                if delivered and r.random() < ledger_share:
                    for kind, amount in (
                        ("sale", total),
                        ("commission", -commission),
                        ("delivery_fee", -fee),
                    ):
                        ledger.append(
                            (ident(f"ledger-{kind}", n * 2 + p), ident("seller", shop), parcel,
                             kind, amount, done + timedelta(days=7), f"{kind}:{parcel}", done, done)
                        )  # fmt: skip
            overall = _overall(statuses)
            paid = method != "cod" or overall in ("delivered", "completed")
            orders.append(
                (order, f"FS-{n:08d}", ident("user", buyer), overall, subtotal, delivery, 0,
                 subtotal + delivery, method, "paid" if paid else "unpaid", "Scale Shopper",
                 phone(buyer), division_name, district_name, area, "House 1, Road 1", zone,
                 placed, placed, placed)
            )  # fmt: skip
            payments.append(
                (ident("payment", n), order, method, subtotal + delivery,
                 ("collected" if method == "cod" else "paid") if paid else "pending",
                 method if method != "cod" else None,
                 f"scale-pay-{n}" if method != "cod" else None, placed, placed)
            )  # fmt: skip
            if overall != "pending" and overall != "cancelled":
                invoices.append(
                    (ident("invoice", n), order, f"INV-S-{n:08d}",
                     {"subtotal_poisha": subtotal, "delivery_fee_poisha": delivery,
                      "discount_poisha": 0, "total_poisha": subtotal + delivery},
                     placed, placed, placed)
                )  # fmt: skip
        await self.copy(
            "orders",
            "id number user_id status subtotal_poisha delivery_fee_poisha discount_poisha "
            "total_poisha payment_method payment_status ship_name ship_phone ship_division "
            "ship_district ship_area ship_line delivery_zone placed_at created_at updated_at",
            orders,
        )
        await self.copy(
            "seller_orders",
            "id order_id seller_id number status subtotal_poisha delivery_fee_poisha "
            "commission_poisha commission_bps cash_collected_poisha cash_collected_at created_at "
            "updated_at",
            parcels,
        )
        await self.copy(
            "order_items",
            "id seller_order_id product_id variant_id product_name product_slug variant_name sku "
            "unit_price_poisha list_price_poisha qty line_total_poisha return_days "
            "needs_prescription created_at updated_at",
            items,
        )
        await self.copy(
            "order_status_events",
            "id seller_order_id from_status to_status actor_type created_at updated_at",
            events,
        )
        await self.copy(
            "payments",
            "id order_id method amount_poisha status provider provider_payment_id created_at "
            "updated_at",
            payments,
        )
        await self.copy(
            "invoices", "id order_id number totals issued_at created_at updated_at", invoices
        )
        await self.copy(
            "seller_ledger_entries",
            "id seller_id seller_order_id type amount_poisha available_at ref created_at "
            "updated_at",
            ledger,
        )

    def _history(
        self,
        events: list[tuple[Any, ...]],
        r: random.Random,
        number: int,
        parcel: uuid.UUID,
        status: str,
        placed: datetime,
        each: float,
    ) -> None:
        """The first and the last move always; the ones between as often as the target allows."""
        if status in CHAIN:
            path = list(CHAIN[: CHAIN.index(status) + 1])
        elif status == "cancelled":
            path = ["pending", "cancelled"]
        else:
            path = [*CHAIN[:5], status]
        wanted = int(each) + (r.random() < each - int(each))
        middle = path[1:-1]
        keep = max(0, min(len(middle), wanted - 2 + (r.random() < 0.35)))
        chosen = [path[0], *[middle[i] for i in sorted(r.sample(range(len(middle)), keep))]]
        if len(path) > 1:
            chosen.append(path[-1])
        before = None
        for step, to in enumerate(chosen):
            at = min(placed + timedelta(hours=step * 9), NOW)
            actor = "customer" if step == 0 else ("courier" if step > 2 else "seller")
            events.append((ident("event", number * 8 + step), parcel, before, to, actor, at, at))
            before = to

    async def payouts(self, start: int, end: int) -> None:
        """A weekly payout for a shop: its row and its line in the ledger."""
        rows, ledger = [], []
        weeks = 26
        for n in range(start, end):
            r = rng("payouts", n)
            for week in range(weeks):
                at = NOW - timedelta(weeks=week + 2)
                amount = r.randrange(5, 200) * 10_000
                payout = ident("payout", n * weeks + week)
                rows.append(
                    (payout, ident("seller", n), amount, "bkash",
                     {"type": "bkash", "account_name": f"Scale shop {n}", "account_number": phone(n),
                      "bank_name": None, "branch": None, "routing_number": None}, "paid",
                     at.date(), f"scale-{n}-{week}", at, at, at)
                )  # fmt: skip
                ledger.append(
                    (ident("ledger-payout", n * weeks + week), ident("seller", n), None, "payout",
                     -amount, at, f"payout:{payout}", at, at)
                )  # fmt: skip
        await self.copy(
            "payouts",
            "id seller_id amount_poisha method account status run_date reference paid_at "
            "created_at updated_at",
            rows,
        )
        await self.copy(
            "seller_ledger_entries",
            "id seller_id seller_order_id type amount_poisha available_at ref created_at "
            "updated_at",
            ledger,
        )

    async def reviews(self, start: int, end: int) -> None:
        """One review for a delivered line, taken in a fixed order."""
        found = await self.conn.fetch(
            "SELECT i.id, i.product_id, s.seller_id, o.user_id, i.created_at "
            "FROM order_items i JOIN seller_orders s ON s.id = i.seller_order_id "
            "JOIN orders o ON o.id = s.order_id "
            "WHERE s.status = 'delivered' AND NOT EXISTS "
            "(SELECT 1 FROM reviews r WHERE r.order_item_id = i.id) "
            "ORDER BY i.id LIMIT $1",
            end - start,
        )
        rows = []
        for n, line in enumerate(found, start):
            r = rng("review", n)
            at = min(line["created_at"] + timedelta(days=r.randrange(5, 30)), NOW)
            rows.append(
                (ident("review", n), line["product_id"], line["seller_id"], line["user_id"],
                 line["id"], r.choices((1, 2, 3, 4, 5), (4, 5, 11, 30, 50))[0],
                 f"{r.choice(ADJECTIVES)} one", "Good product, delivered as described.", True, at,
                 at)
            )  # fmt: skip
        await self.copy(
            "reviews",
            "id product_id seller_id user_id order_item_id rating title body verified_buyer "
            "created_at updated_at",
            rows,
        )

    async def carts(self, start: int, end: int) -> None:
        carts, lines = [], []
        for n in range(start, end):
            r = rng("cart", n)
            user = n * 10 % self.sizes.users
            at = NOW - timedelta(days=r.randrange(0, 60))
            carts.append((ident("cart", n), ident("user", user), at, at))
            for i, product in enumerate(r.sample(range(1, self.sizes.products), 2)):
                lines.append(
                    (ident("cart-line", n * 2 + i), ident("cart", n),
                     ident("variant", product * 4), 1, price(product, 0), at, at)
                )  # fmt: skip
        await self.copy("carts", "id user_id created_at updated_at", carts)
        await self.copy(
            "cart_items",
            "id cart_id variant_id qty price_at_add_poisha created_at updated_at",
            lines,
        )

    async def audit(self, start: int, end: int) -> None:
        rows = []
        for n in range(start, end):
            r = rng("audit", n)
            action, entity, role = r.choice(ACTIONS)
            at = moment(n, self.sizes.audit)
            rows.append(
                (ident("audit", n), ident("user", r.randrange(self.sizes.sellers)), role, action,
                 entity, str(ident(entity, r.randrange(self.sizes.products))), None,
                 {"status": "active"}, "127.0.0.1", f"scale-{n}", at, at)
            )  # fmt: skip
        await self.copy(
            "audit_logs",
            "id actor_user_id actor_role action entity_type entity_id before after ip request_id "
            "created_at updated_at",
            rows,
        )

    async def sms(self, start: int, end: int) -> None:
        rows = []
        for n in range(start, end):
            r = rng("sms", n)
            at = moment(n, self.sizes.sms)
            rows.append(
                (ident("sms", n), phone(r.randrange(self.sizes.users)), r.choice(TEMPLATES), 1,
                 "fake", "sent", f"scale-{n}", 1, at, at, at)
            )  # fmt: skip
        await self.copy(
            "sms_messages",
            "id to_phone template parts provider status provider_message_id attempts sent_at "
            "created_at updated_at",
            rows,
        )


def _overall(statuses: list[str]) -> str:
    from app.modules.orders.state_machine import overall_status

    return overall_status(statuses)


async def fill(url: str, sizes: Sizes) -> None:
    conn = await asyncpg.connect(url)
    try:
        loader = Loader(conn, sizes)
        await loader.prepare()
        await loader.past_months()
        began = time.perf_counter()
        await loader.stage("users", sizes.users, loader.users)
        await loader.stage("sellers", sizes.sellers, loader.shops)
        await loader.stage("products", sizes.products, loader.products, 5_000)
        await loader.stage("orders", sizes.orders, loader.orders, 10_000)
        await loader.stage("payouts", sizes.sellers, loader.payouts, 250)
        await loader.stage("reviews", sizes.reviews, loader.reviews, 10_000)
        await loader.stage("carts", sizes.users // 20, loader.carts, 5_000)
        await loader.stage("audit", sizes.audit, loader.audit)
        await loader.stage("sms", sizes.sms, loader.sms)
        print("vacuum analyze ...", flush=True)
        await conn.execute("VACUUM (ANALYZE)", timeout=1800)
        print(f"done in {time.perf_counter() - began:.0f}s")
        for table in (
            "users", "sellers", "products", "product_variants", "orders", "seller_orders",
            "order_items", "order_status_events", "seller_ledger_entries", "payouts", "reviews",
            "audit_logs", "sms_messages",
        ):  # fmt: skip
            count = await conn.fetchval(f'SELECT count(*) FROM "{table}"')  # noqa: S608
            print(f"  {table}: {count:,}")
        size = await conn.fetchval("SELECT pg_size_pretty(pg_database_size(current_database()))")
        print(f"  database size: {size}")
    finally:
        await conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Fill a throwaway database with volume.")
    parser.add_argument("--preset", choices=list(PRESETS), default="medium")
    for field in fields(Sizes):
        parser.add_argument(f"--{field.name}", type=int)
    args = parser.parse_args()
    sizes = replace(
        PRESETS[args.preset],
        **{f.name: getattr(args, f.name) for f in fields(Sizes) if getattr(args, f.name)},
    )
    settings = get_settings()
    url = make_url(settings.DATABASE_MIGRATE_URL or settings.DATABASE_URL)
    if settings.ENV != "development" or not is_throwaway(url.database or ""):
        raise SystemExit(
            f"Refusing: only a development database with 'scale' or 'load' in its name, "
            f"not {url.database}. Run it through scripts.with_database."
        )
    asyncio.run(fill(url.set(drivername="postgresql").render_as_string(hide_password=False), sizes))


if __name__ == "__main__":
    main()
