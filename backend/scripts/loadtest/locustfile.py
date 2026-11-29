"""Shoppers who browse, search, fill a cart and check out.

    uv run locust -f scripts/loadtest/locustfile.py --headless -u 50 -r 10 -t 2m \
        --host http://127.0.0.1:8020 --csv results/load

Needs the file made by prepare.py (path in LOADTEST_DATA, default loadtest.json). Every simulated
shopper sends its own X-Forwarded-For address, so the per visitor rate limits see 50 visitors and
not one. That only works against an API that is reached directly (never through the real nginx,
which adds the true address). Never point this at a live site with real customers.

Phase: 8
"""

import itertools
import json
import os
import random
import uuid
from pathlib import Path
from typing import Any

from locust import HttpUser, between, events, task

DATA: dict[str, Any] = json.loads(
    Path(os.environ.get("LOADTEST_DATA", "loadtest.json")).read_text(encoding="utf-8")
)
V = "/api/v1"
# without a search server the development index holds every product in the API's memory and
# searches it in Python: on a large catalogue that measures the stand-in, not the database
SEARCH = os.environ.get("LOADTEST_SKIP_SEARCH", "") != "1"
# shoppers from the end of the list: the flash sale test uses the first ones
NEXT = itertools.count(len(DATA["shoppers"]) - 1, -1)
BROWSE = ("home", "categories", "product", "search", "suggest", "listing", "reviews")
CHECKOUT = ("cart add", "cart", "quote", "place")


class Shopper(HttpUser):
    wait_time = between(1, 3)

    def on_start(self) -> None:
        number = next(NEXT)
        who = DATA["shoppers"][number]
        self.address_id = who["address_id"]
        self.client.headers["X-Forwarded-For"] = f"10.{number // 250}.{number % 250}.1"
        self.client.post(
            f"{V}/auth/login",
            json={"identifier": who["phone"], "password": DATA["password"]},
            name="login",
        )
        self.products: dict[str, str] = {}

    def csrf(self) -> dict[str, str]:
        return {"X-CSRF-Token": self.client.cookies.get("freya_csrf", "")}

    @task(4)
    def home(self) -> None:
        self.client.get(f"{V}/home", name="home")

    @task(1)
    def categories(self) -> None:
        self.client.get(f"{V}/categories", name="categories")

    @task(8)
    def product(self) -> None:
        slug = random.choice(DATA["products"])  # noqa: S311  # nosec B311
        r = self.client.get(f"{V}/products/{slug}", name="product")
        if r.ok:
            body = r.json()
            self.client.get(f"{V}/products/{body['id']}/reviews", name="reviews")

    @task(4)
    def search(self) -> None:
        if not SEARCH:
            return
        word = random.choice(DATA["search_words"])  # noqa: S311  # nosec B311
        self.client.get(f"{V}/search/suggest", params={"q": word[:4]}, name="suggest")
        self.client.get(f"{V}/search", params={"q": word}, name="search")

    @task(2)
    def listing(self) -> None:
        self.client.get(f"{V}/products", params={"sort": "popular", "limit": 20}, name="listing")

    @task(3)
    def add_to_cart(self) -> None:
        self.client.post(
            f"{V}/cart/items",
            json={"variant_id": random.choice(DATA["variants"]), "qty": 1},  # noqa: S311  # nosec B311
            headers=self.csrf(),
            name="cart add",
        )

    @task(1)
    def checkout(self) -> None:
        cart = self.client.get(f"{V}/cart", name="cart")
        if not cart.ok or not cart.json().get("item_count"):
            self.add_to_cart()
        ask = {"address_id": self.address_id}
        quote = self.client.post(f"{V}/checkout/quote", json=ask, headers=self.csrf(), name="quote")
        if not quote.ok:
            return
        body = quote.json()
        if not body["can_place"]:
            self.client.delete(f"{V}/cart", headers=self.csrf(), name="cart clear")
            return
        self.client.post(
            f"{V}/checkout/place",
            json={**ask, "expected_total_poisha": body["total_poisha"]},
            headers={**self.csrf(), "Idempotency-Key": str(uuid.uuid4())},
            name="place",
        )


@events.quitting.add_listener
def summary(environment: Any, **_: Any) -> None:
    """p95 for the two groups the plan names: browsing and checking out."""
    stats = environment.stats
    for label, names in (("browse", BROWSE), ("checkout", CHECKOUT)):
        merged: dict[int, int] = {}
        total = failed = 0
        for entry in stats.entries.values():
            if entry.name not in names:
                continue
            total += entry.num_requests
            failed += entry.num_failures
            for ms, count in entry.response_times.items():
                merged[ms] = merged.get(ms, 0) + count
        seen, p95 = 0, 0
        for ms in sorted(merged):
            seen += merged[ms]
            if seen >= 0.95 * sum(merged.values()):
                p95 = ms
                break
        print(f"RESULT {label}: requests={total} failures={failed} p95_ms={p95}")
    print(
        f"RESULT all: requests={stats.total.num_requests} failures={stats.total.num_failures} "
        f"rps={stats.total.total_rps:.1f}"
    )
