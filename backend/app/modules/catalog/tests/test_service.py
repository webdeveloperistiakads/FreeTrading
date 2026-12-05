"""Business rule tests for catalog.

Phase: 3
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import get_json
from app.modules.catalog import events as catalog_events
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.catalog.exceptions import (
    CategoryNotFound,
    DuplicateSku,
    InvalidStatusChange,
    OutOfStock,
    ProductNotFound,
    RejectionReasonRequired,
)
from app.modules.catalog.schemas import ProductIn, VariantIn
from app.modules.catalog.service import sanitize_html, sized_key, slugify
from tests.factories import create_category, create_product, create_seller


async def world(session: AsyncSession):  # type: ignore[no-untyped-def]
    catalog_events.register_event_handlers()  # like the app: a change clears the cached pages
    seller = await create_seller(session, "shop-a")
    electronics = await create_category(
        session, "electronics", name="Electronics", tint="sky", sort_order=1
    )
    audio = await create_category(session, "audio", name="Audio", parent_id=electronics)
    fashion = await create_category(session, "fashion", name="Fashion", sort_order=2)
    return seller, electronics, audio, fashion


def test_small_helpers() -> None:
    assert slugify("Electric Kettle 1.8 L!") == "electric-kettle-1-8-l"
    assert sized_key("images/ab-800.webp", 320) == "images/ab-320.webp"
    assert sized_key("images/products/kettle-1.jpg", 320) == "images/products/kettle-1.jpg"
    dirty = '<p onclick="x()">Hi <script>alert(1)</script><a href="javascript:bad()">l</a><a href="https://ok.com">ok</a></p>'
    clean = sanitize_html(dirty)
    assert "script" not in clean and "onclick" not in clean and "javascript:" not in clean
    assert 'href="https://ok.com"' in clean and "noopener" in clean


async def test_category_tree_counts_and_breadcrumbs(db_session: AsyncSession) -> None:
    seller, electronics, audio, fashion = await world(db_session)
    await create_product(db_session, seller_id=seller, category_id=audio, name="Earbuds")
    await create_product(db_session, seller_id=seller, category_id=electronics, name="Charger")
    await create_product(
        db_session, seller_id=seller, category_id=fashion, name="Shirt", status="draft"
    )
    service = build_catalog_service(db_session)

    tree = await service.category_tree()
    assert [c.slug for c in tree] == ["electronics", "fashion"]
    assert (
        tree[0].product_count == 2
        and tree[0].children[0].slug == "audio"
        and tree[0].children[0].product_count == 1
    )
    assert tree[1].product_count == 0  # a draft is not counted
    assert tree[0].tint == "sky"

    detail = await service.category_detail("audio")
    assert [c.name for c in detail.breadcrumbs] == ["Electronics", "Audio"]
    assert detail.filters.ratings == [4, 3, 2, 1]
    with pytest.raises(CategoryNotFound):
        await service.category_detail("nope")


async def test_only_public_products_are_listed(db_session: AsyncSession) -> None:
    seller, electronics, _, _ = await world(db_session)
    shut = await create_seller(db_session, "closed-shop")
    for name, status in [
        ("Live", "active"),
        ("Draft", "draft"),
        ("Pending", "pending_review"),
        ("Archived", "archived"),
        ("Rejected", "rejected"),
    ]:
        await create_product(
            db_session, seller_id=seller, category_id=electronics, name=name, status=status
        )
    hidden = await create_product(
        db_session, seller_id=seller, category_id=electronics, name="Deleted"
    )
    await create_product(
        db_session, seller_id=shut, category_id=electronics, name="From closed shop"
    )
    service = build_catalog_service(db_session)
    await service.soft_delete(hidden)
    await service.sellers.repo.session.execute(  # the shop is switched off
        text("UPDATE sellers SET is_active = false WHERE slug = 'closed-shop'")
    )
    names = [p.name for p in (await service.list_products(limit=50)).items]
    assert names == ["Live"]
    with pytest.raises(ProductNotFound):
        await service.get_product("archived")
    with pytest.raises(ProductNotFound):
        await service.get_product("from-closed-shop")


async def test_filters_and_sorting(db_session: AsyncSession) -> None:
    seller, electronics, audio, fashion = await world(db_session)
    now = datetime.now(UTC)
    await create_product(
        db_session,
        seller_id=seller,
        category_id=audio,
        name="Cheap",
        price_poisha=50_000,
        rating_avg=3.5,
        sold_count=5,
        created_at=now - timedelta(days=3),
    )
    await create_product(
        db_session,
        seller_id=seller,
        category_id=electronics,
        name="Mid",
        price_poisha=150_000,
        rating_avg=4.5,
        sold_count=50,
        created_at=now - timedelta(days=2),
    )
    await create_product(
        db_session,
        seller_id=seller,
        category_id=fashion,
        name="Pricey",
        price_poisha=900_000,
        rating_avg=4.9,
        sold_count=20,
        created_at=now - timedelta(days=1),
    )
    service = build_catalog_service(db_session)

    async def names(**kw: object) -> list[str]:
        return [p.name for p in (await service.list_products(limit=50, **kw)).items]  # type: ignore[arg-type]

    assert await names(sort="price_asc") == ["Cheap", "Mid", "Pricey"]
    assert await names(sort="price_desc") == ["Pricey", "Mid", "Cheap"]
    assert await names(sort="popular") == ["Mid", "Pricey", "Cheap"]
    assert await names(sort="newest") == ["Pricey", "Mid", "Cheap"]
    assert await names(sort="rating") == ["Pricey", "Mid", "Cheap"]
    assert await names(category="electronics", sort="price_asc") == [
        "Cheap",
        "Mid",
    ]  # includes sub-categories
    assert await names(category="audio") == ["Cheap"]
    assert await names(min_price_poisha=100_000, sort="price_asc") == ["Mid", "Pricey"]
    assert await names(max_price_poisha=100_000) == ["Cheap"]
    assert await names(rating=4.5, sort="price_asc") == ["Mid", "Pricey"]
    assert await names(seller_slug="shop-a", sort="price_asc") == ["Cheap", "Mid", "Pricey"]
    assert await names(seller_slug="nobody") == []
    with pytest.raises(CategoryNotFound):
        await names(category="nope")


@pytest.mark.parametrize("sort", ["popular", "newest", "price_asc", "price_desc", "rating"])
async def test_cursor_pages_cover_everything_once(db_session: AsyncSession, sort: str) -> None:
    seller, electronics, _, _ = await world(db_session)
    now = datetime.now(UTC)
    for i in range(7):  # ties on purpose: the id breaks them
        await create_product(
            db_session,
            seller_id=seller,
            category_id=electronics,
            name=f"P{i}",
            price_poisha=(i % 3 + 1) * 10_000,
            rating_avg=3 + (i % 2),
            sold_count=i % 4,
            created_at=now - timedelta(hours=i // 2),
        )
    service = build_catalog_service(db_session)
    seen: list[str] = []
    cursor = None
    pages = 0
    while True:
        page = await service.list_products(sort=sort, limit=3, cursor=cursor)  # type: ignore[arg-type]
        seen += [p.name for p in page.items]
        pages += 1
        if page.next_cursor is None:
            break
        cursor = page.next_cursor
    assert sorted(seen) == [f"P{i}" for i in range(7)] and len(set(seen)) == 7
    assert pages == 3


async def test_card_and_detail_fields(db_session: AsyncSession) -> None:
    seller, electronics, audio, _ = await world(db_session)
    pid = await create_product(
        db_session,
        seller_id=seller,
        category_id=audio,
        name="Earbuds",
        price_poisha=129_000,
        compare_at_poisha=215_000,
        description="<ul><li>Noise cancelling</li><li>30 hour battery</li></ul><script>x</script>",
        tint="sky",
        return_days=3,
    )
    service = build_catalog_service(db_session)
    await service.add_image(pid, "images/products/earbuds-1.jpg", alt="front")
    await service.add_image(pid, "images/abc-800.webp", alt="side")
    detail = await service.get_product("earbuds")
    assert (detail.price_poisha, detail.price_display) == (129_000, "Tk 1,290")
    assert (detail.compare_at_price_poisha, detail.discount_percent) == (215_000, 40)
    assert detail.category_slug == "electronics" and detail.subcategory == "Audio"
    assert detail.in_stock and detail.return_days == 3 and detail.tint == "sky"
    assert (
        detail.about == ["Noise cancelling", "30 hour battery"]
        and "<script" not in detail.description_html
    )
    assert detail.seller.slug == "shop-a" and detail.seller.initials == "SA"
    assert (
        detail.delivery.inside_dhaka.fee_display == "Tk 60"
        and detail.delivery.outside_dhaka.fee_display == "Tk 120"
    )
    assert detail.image_url and detail.image_url.endswith("images/products/earbuds-1.jpg")
    second = detail.images[1]
    assert second.url.endswith("images/abc-800.webp") and second.thumb_url.endswith(
        "images/abc-320.webp"
    )
    assert second.large_url.endswith("images/abc-1600.webp")
    assert (
        detail.variants[0].stock_available == 10 and detail.variants[0].price_display == "Tk 1,290"
    )
    related = await service.related_products(pid)
    assert related == []
    other = await create_product(
        db_session, seller_id=seller, category_id=audio, name="Speaker", sold_count=9
    )
    assert [p.name for p in await service.related_products(pid, 9)] == [
        "Speaker"
    ]  # a new limit is a new cache key
    with pytest.raises(ProductNotFound):
        await service.related_products(uuid.uuid4())
    assert other != pid


async def test_stock_rules_and_movements(db_session: AsyncSession) -> None:
    seller, electronics, _, _ = await world(db_session)
    pid = await create_product(
        db_session, seller_id=seller, category_id=electronics, name="Kettle", stock=2
    )
    service = build_catalog_service(db_session)
    variant = (await service.get_product("kettle")).variants[0].id
    assert await service.adjust_stock(variant, 5, "restock") == 7
    assert await service.adjust_stock(variant, -7, "manual") == 0
    assert not (await service.get_product("kettle")).in_stock
    with pytest.raises(OutOfStock) as caught:
        await service.adjust_stock(variant, -1, "manual")
    assert caught.value.message == "Only 0 left in stock."
    with pytest.raises(ValueError):
        await service.adjust_stock(variant, 1, "order_reserved")
    with pytest.raises(ProductNotFound):
        await service.adjust_stock(uuid.uuid4(), 1, "manual")
    assert pid


async def test_status_flow(db_session: AsyncSession) -> None:
    seller, electronics, _, _ = await world(db_session)
    pid = await create_product(
        db_session, seller_id=seller, category_id=electronics, name="Lamp", status="draft"
    )
    service = build_catalog_service(db_session)
    with pytest.raises(ProductNotFound):
        await service.get_product("lamp")
    with pytest.raises(InvalidStatusChange):
        await service.set_status(pid, "active")  # a draft must be reviewed first
    await service.set_status(pid, "pending_review")
    with pytest.raises(RejectionReasonRequired):
        await service.set_status(pid, "rejected")
    await service.set_status(pid, "rejected", "Blurry photos")
    product = await service.repo.get_by_id(pid)
    assert product is not None and product.rejection_reason == "Blurry photos"
    await service.set_status(pid, "pending_review")
    await service.set_status(pid, "active")
    assert (await service.get_product("lamp")).name == "Lamp"
    await service.set_status(pid, "archived")
    with pytest.raises(ProductNotFound):
        await service.get_product("lamp")
    with pytest.raises(ProductNotFound):
        await service.set_status(uuid.uuid4(), "active")


async def test_create_rules(db_session: AsyncSession) -> None:
    seller, electronics, _, _ = await world(db_session)
    await create_product(
        db_session, seller_id=seller, category_id=electronics, name="One", slug="one"
    )
    service = build_catalog_service(db_session)
    with pytest.raises(DuplicateSku):
        await service.create_product(
            ProductIn(
                seller_id=seller,
                category_id=electronics,
                name="Again",
                variants=[VariantIn(sku="SKU-one", name="x", price_poisha=100)],
            )
        )
    with pytest.raises(ProductNotFound):
        await service.update_product(uuid.uuid4(), name="x")
    with pytest.raises(ProductNotFound):
        await service.soft_delete(uuid.uuid4())
    with pytest.raises(ProductNotFound):
        await service.add_image(uuid.uuid4(), "k")
    assert (
        await service.product_id_for_slug("one")
        and await service.product_id_for_slug("zzz") is None
    )


async def test_cache_is_filled_and_cleared_when_a_product_changes(db_session: AsyncSession) -> None:
    catalog_events.register_event_handlers()
    seller, electronics, _, _ = await world(db_session)
    pid = await create_product(
        db_session, seller_id=seller, category_id=electronics, name="Old name"
    )
    service = build_catalog_service(db_session)
    assert (await service.get_product("old-name")).name == "Old name"
    assert await get_json("catalog:product:old-name") is not None  # cached for 60 seconds
    await service.update_product(pid, name="New name")  # publishes product_changed
    assert await get_json("catalog:product:old-name") is None
    assert (await service.get_product("old-name")).name == "New name"


async def test_search_documents(db_session: AsyncSession) -> None:
    seller, electronics, audio, _ = await world(db_session)
    live = await create_product(
        db_session, seller_id=seller, category_id=audio, name="Earbuds Pro", price_poisha=99_000
    )
    draft = await create_product(
        db_session, seller_id=seller, category_id=audio, name="Hidden", status="draft"
    )
    service = build_catalog_service(db_session)
    doc = await service.search_document(live)
    assert doc is not None
    assert (
        doc["name"] == "Earbuds Pro" and doc["price_poisha"] == 99_000 and doc["in_stock"] is True
    )
    assert doc["category_path"] == "Electronics > Audio" and doc["category_slugs"] == [
        "electronics",
        "audio",
    ]
    assert await service.search_document(draft) is None
    docs, gone, last = await service.search_documents_page(None, 50)
    assert [d["name"] for d in docs] == ["Earbuds Pro"] and gone == [draft] and last is not None
    assert await service.search_documents_page(last, 50) == ([], [], None)
