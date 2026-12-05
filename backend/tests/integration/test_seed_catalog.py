"""Seed the storefront's real mock catalog, then browse it through the public API with no login.

This is the "every browse page loads from the API" check, on 141 products.
"""

import time

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.money import format_tk
from scripts.seed import run

API = "/api/v1"


@pytest.fixture
async def seeded(db_session: AsyncSession) -> dict[str, int]:
    return await run(db_session)


async def test_seed_creates_everything_and_can_be_repeated(
    db_session: AsyncSession, seeded: dict[str, int]
) -> None:
    assert seeded["products_created"] == 141 and seeded["sellers"] == 10 and seeded["pages"] == 14
    assert seeded["flash_items"] == 6 and seeded["categories"] > 13
    again = await run(db_session)
    assert again["products_created"] == 0 and again["products_skipped"] == 141


async def test_every_browse_page_loads_without_a_login(
    db_client: httpx.AsyncClient, seeded: dict[str, int]
) -> None:
    home = (await db_client.get(f"{API}/home")).json()
    assert len(home["hero_banners"]) == 3 and home["flash_sale"]["up_to_percent"] == 40
    assert len(home["flash_sale"]["products"]) == 6 and len(home["categories"]) == 13
    assert [s["type"] for s in home["sections"]] == ["best_sellers", "new_arrivals", "category"]
    assert home["hero_banners"][0]["extra"]["primary_cta"]["href"] == "/search?q="

    categories = (await db_client.get(f"{API}/categories")).json()
    assert [c["slug"] for c in categories if c["show_in_nav"]][:2] == ["electronics", "mobiles"]
    for category in categories:
        listing = await db_client.get(f"{API}/products?category={category['slug']}&limit=5")
        assert listing.status_code == 200 and listing.json()["items"], category["slug"]
        assert (await db_client.get(f"{API}/categories/{category['slug']}")).status_code == 200

    kettle = (await db_client.get(f"{API}/products/electric-kettle-1-8l-steel")).json()
    assert (
        kettle["name"] == "Electric kettle 1.8 L, stainless steel"
        and kettle["price_display"] == "Tk 1,650"
    )
    assert kettle["flash"]["sale_price_display"] == "Tk 1,150" and kettle["discount_percent"] == 0
    assert kettle["seller"]["name"] == "Rannaghor Store" and kettle["images"][0]["url"].endswith(
        "images/products/electric-kettle-1.jpg"
    )
    earbuds = (
        await db_client.get(f"{API}/products/wireless-earbuds-active-noise-cancelling")
    ).json()
    assert [v["name"] for v in earbuds["variants"]] == [
        "Midnight black",
        "Pearl white",
        "Ocean blue",
    ]
    assert (
        earbuds["variants"][0]["swatch"] == "#15181d"
        and earbuds["attributes"][0]["name"] == "Bluetooth"
    )
    assert len(earbuds["about"]) == 4

    pages = [
        p
        for p in (
            "help",
            "how-to-buy",
            "track-order",
            "returns",
            "contact",
            "about",
            "terms",
            "privacy",
            "refund-policy",
            "shipping-policy",
            "sell",
            "seller/login",
            "seller/plans",
            "seller/policy",
        )
    ]
    for slug in pages:
        page = await db_client.get(f"{API}/pages/{slug}")
        assert page.status_code == 200, slug
        assert page.json()["body"]["meta"]["path"] == f"/{slug}"


async def test_medicines_are_marked_and_search_finds_typos(
    db_client: httpx.AsyncClient, seeded: dict[str, int]
) -> None:
    rx = (await db_client.get(f"{API}/products/gastrocap-20-mg")).json()
    assert (
        rx["is_medicine"] is True
        and rx["needs_prescription"] is True
        and rx["category_slug"] == "medicine"
    )
    found = (await db_client.get(f"{API}/search?q=ketle")).json()
    assert "Electric kettle 1.8 L, stainless steel" in [i["name"] for i in found["items"]]
    only_medicine = (await db_client.get(f"{API}/search?q=&is_medicine=true&limit=100")).json()
    assert only_medicine["total"] > 10 and all(i["is_medicine"] for i in only_medicine["items"])
    suggestions = (await db_client.get(f"{API}/search/suggest?q=kett")).json()
    assert suggestions["products"][0]["name"].startswith("Electric kettle") and suggestions[
        "products"
    ][0]["price_display"] == format_tk(165000)


async def test_warm_product_page_is_fast(
    db_client: httpx.AsyncClient, seeded: dict[str, int]
) -> None:
    url = f"{API}/products/electric-kettle-1-8l-steel"
    await db_client.get(url)  # warm the cache
    started = time.perf_counter()
    for _ in range(10):
        assert (await db_client.get(url)).status_code == 200
    average_ms = (time.perf_counter() - started) * 100  # 10 requests -> ms per request
    assert average_ms < 200, f"{average_ms:.0f} ms per warm product page"
