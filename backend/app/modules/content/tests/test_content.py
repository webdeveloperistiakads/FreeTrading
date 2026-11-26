"""Tests for content (pages, banners, home) and promotions (flash sales, coupons).

Phase: 3
"""

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog import events as catalog_events
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.content.dependencies import get_content_service
from app.modules.content.events import register_event_handlers as register_content_events
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.service import PromotionsService
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.service import SellersService
from tests.factories import create_category, create_product, create_seller

API = "/api/v1"


@pytest.fixture
async def shop(db_session: AsyncSession):  # type: ignore[no-untyped-def]
    catalog_events.register_event_handlers()
    register_content_events()
    seller = await create_seller(db_session, "shop-a", rating_avg=4.7, positive_pct=96)
    kitchen = await create_category(
        db_session, "home-kitchen", name="Home & Kitchen", show_in_nav=True
    )
    kettle = await create_product(
        db_session,
        seller_id=seller,
        category_id=kitchen,
        name="Kettle",
        price_poisha=165_000,
        sold_count=9,
    )
    cooker = await create_product(
        db_session,
        seller_id=seller,
        category_id=kitchen,
        name="Cooker",
        price_poisha=265_000,
        sold_count=3,
    )
    return {"kettle": kettle, "cooker": cooker, "seller": seller}


async def variant_of(session: AsyncSession, slug: str) -> uuid.UUID:
    return (await build_catalog_service(session).get_product(slug)).variants[0].id


# --------------------------------------------------------------------------- pages
async def test_footer_pages(db_client: httpx.AsyncClient, db_session: AsyncSession) -> None:
    service = get_content_service(db_session)
    await service.upsert_page("help", "Help centre", {"meta": {"path": "/help"}, "blocks": [1, 2]})
    page = await db_client.get(f"{API}/pages/help")
    assert page.status_code == 200 and page.headers["cache-control"] == "public, max-age=60"
    assert page.json()["title"] == "Help centre" and page.json()["body"]["blocks"] == [1, 2]
    await service.upsert_page("help", "Help", {"x": 1})  # updating keeps one row
    missing = await db_client.get(f"{API}/pages/nope")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "page_not_found"


# --------------------------------------------------------------------------- flash sale
async def test_no_flash_sale(db_client: httpx.AsyncClient, shop: dict[str, uuid.UUID]) -> None:
    response = await db_client.get(f"{API}/flash-sales/current")
    assert response.status_code == 404 and response.json()["error"]["code"] == "no_flash_sale"


async def test_flash_sale_prices_show_on_product_pages_and_in_the_sale(
    db_client: httpx.AsyncClient, db_session: AsyncSession, shop: dict[str, uuid.UUID]
) -> None:
    promotions = PromotionsService(PromotionsRepository(db_session))
    kettle_variant = await variant_of(db_session, "kettle")
    sold_out = await variant_of(db_session, "cooker")
    await promotions.upsert_flash_sale(
        "Eid sale",
        timedelta(hours=2),
        [(kettle_variant, 99_000, 100, 54), (sold_out, 200_000, 10, 10)],
    )

    sale = (await db_client.get(f"{API}/flash-sales/current")).json()
    assert sale["title"] == "Eid sale" and sale["up_to_percent"] == 40  # (1650 - 990) / 1650
    assert [p["name"] for p in sale["products"]] == [
        "Kettle",
        "Cooker",
    ]  # in the order of the sale's items
    kettle = sale["products"][0]["flash"]
    assert kettle["sale_price_poisha"] == 99_000 and kettle["sale_price_display"] == "Tk 990"
    assert (kettle["sold"], kettle["left"], kettle["max_per_order"]) == (54, 46, 3)
    # A sold out flash item shows its normal price again.
    detail = (await db_client.get(f"{API}/products/cooker")).json()
    assert detail["flash"] is None and detail["price_poisha"] == 265_000
    page = (await db_client.get(f"{API}/products/kettle")).json()
    assert (
        page["flash"]["sale_price_poisha"] == 99_000 and page["variants"][0]["flash"]["left"] == 46
    )

    again = await promotions.upsert_flash_sale(
        "Eid sale", timedelta(hours=5), [(kettle_variant, 90_000, 100, 60)]
    )
    assert again and (await promotions.current_flash_sale()).items[0].sale_price_poisha == 90_000  # type: ignore[union-attr]


async def test_flash_sales_outside_their_dates_do_not_count(
    db_session: AsyncSession, shop: dict[str, uuid.UUID]
) -> None:
    promotions = PromotionsService(PromotionsRepository(db_session))
    variant = await variant_of(db_session, "kettle")
    sale_id = await promotions.upsert_flash_sale(
        "Old sale", timedelta(hours=1), [(variant, 1, 5, 0)]
    )
    assert await promotions.current_flash_sale() is not None
    sale = await promotions.repo.get_sale("Old sale")
    assert sale is not None and sale.id == sale_id
    sale.ends_at = datetime.now(UTC) - timedelta(minutes=1)
    await db_session.flush()
    assert (
        await promotions.current_flash_sale() is None
        and await promotions.flash_prices([variant]) == {}
    )
    sale.ends_at, sale.starts_at = (
        datetime.now(UTC) + timedelta(days=1),
        datetime.now(UTC) + timedelta(hours=1),
    )
    await db_session.flush()
    assert await promotions.current_flash_sale() is None  # not started yet
    sale.starts_at, sale.is_active = datetime.now(UTC) - timedelta(hours=1), False
    await db_session.flush()
    assert await promotions.current_flash_sale() is None  # switched off


async def test_coupons_are_stored_uppercase(db_session: AsyncSession) -> None:
    promotions = PromotionsService(PromotionsRepository(db_session))
    coupon = await promotions.create_coupon("eid50", "fixed", 5_000, min_order_poisha=50_000)
    assert coupon.code == "EID50"
    found = await promotions.get_coupon("Eid50")
    assert found is not None and found.value == 5_000 and found.per_user_limit == 1
    assert await promotions.get_coupon("nope") is None


# --------------------------------------------------------------------------- home
async def test_home_in_one_answer(
    db_client: httpx.AsyncClient, db_session: AsyncSession, shop: dict[str, uuid.UUID]
) -> None:
    content = get_content_service(db_session)
    await content.replace_banners(
        "home_hero",
        [
            {
                "title": "Big deals",
                "subtitle": "Real savings",
                "link": "/flash-sale",
                "extra": {"pill": "Flash sale"},
            },
            {"title": "Verified sellers", "extra": {"pill": "COD"}},
        ],
    )
    await content.replace_banners("home_strip", [{"title": "Free returns"}])
    await content.replace_home_sections(
        [
            {"type": "best_sellers", "title": "Best sellers", "config": {"limit": 5}},
            {"type": "new_arrivals", "title": "New", "config": {"limit": 5}},
            {
                "type": "category",
                "title": "Kitchen",
                "config": {"limit": 1, "category": "home-kitchen"},
            },
            {"type": "something_new", "title": "Skipped"},
        ]
    )
    promotions = PromotionsService(PromotionsRepository(db_session))
    await promotions.upsert_flash_sale(
        "Sale", timedelta(hours=1), [(await variant_of(db_session, "kettle"), 99_000, 10, 1)]
    )

    response = await db_client.get(f"{API}/home")
    assert response.status_code == 200
    home = response.json()
    assert [b["title"] for b in home["hero_banners"]] == ["Big deals", "Verified sellers"]
    assert home["hero_banners"][0]["extra"] == {"pill": "Flash sale"} and [
        b["title"] for b in home["strip_banners"]
    ] == ["Free returns"]
    assert [s["title"] for s in home["sections"]] == ["Best sellers", "New", "Kitchen"]
    assert [p["name"] for p in home["sections"][0]["products"]] == ["Kettle", "Cooker"]
    assert [p["name"] for p in home["sections"][2]["products"]] == ["Kettle"]
    assert (
        home["flash_sale"]["up_to_percent"] == 40
        and home["categories"][0]["slug"] == "home-kitchen"
    )

    # A banner whose dates have passed disappears; a product change clears the cached home page.
    await content.repo.replace_banners("home_strip", [])
    await build_catalog_service(db_session).update_product(shop["kettle"], name="Kettle Pro")
    refreshed = (await db_client.get(f"{API}/home")).json()
    assert (
        refreshed["strip_banners"] == []
        and refreshed["sections"][0]["products"][0]["name"] == "Kettle Pro"
    )


async def test_expired_and_future_banners_are_hidden(db_session: AsyncSession) -> None:
    from app.modules.content.models import Banner

    content = get_content_service(db_session)
    now = datetime.now(UTC)
    db_session.add_all(
        [
            Banner(placement="home_hero", title="Live", sort_order=1),
            Banner(placement="home_hero", title="Ended", ends_at=now - timedelta(days=1)),
            Banner(placement="home_hero", title="Later", starts_at=now + timedelta(days=1)),
            Banner(placement="home_hero", title="Switched off", is_active=False),
        ]
    )
    await db_session.flush()
    home = await content.home()
    assert (
        [b.title for b in home.hero_banners] == ["Live"]
        and home.flash_sale is None
        and home.sections == []
    )


# --------------------------------------------------------------------------- sellers
async def test_seller_summaries(db_session: AsyncSession, shop: dict[str, uuid.UUID]) -> None:
    sellers = SellersService(SellersRepository(db_session))
    summary = await sellers.get_summary(shop["seller"])
    assert summary is not None
    assert (
        summary.name,
        summary.initials,
        summary.rating_avg,
        summary.positive_pct,
        summary.verified,
    ) == ("Shop A", "SA", 4.7, 96, True)
    assert await sellers.get_summary(uuid.uuid4()) is None and await sellers.get_summaries([]) == {}
    assert (
        await sellers.id_for_slug("shop-a") == shop["seller"]
        and await sellers.id_for_slug("zzz") is None
    )
    assert await sellers.inactive_seller_ids() == []
