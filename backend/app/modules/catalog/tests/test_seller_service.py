"""Business rules of a shop's own products and stock."""

import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.storage import get_storage
from app.modules.catalog.dependencies import build_catalog_service, get_seller_catalog
from app.modules.catalog.exceptions import (
    BelowReserved,
    CategoryNotFound,
    DuplicateSku,
    ImageNotFound,
    InvalidStatusChange,
    LastVariant,
    ProductNotFound,
    TooMany,
    VariantNotFound,
)
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.seller_schemas import (
    SellerImageIn,
    SellerProductIn,
    SellerProductOut,
    SellerProductUpdateIn,
    SellerVariantIn,
    SellerVariantUpdateIn,
)
from app.modules.sellers.exceptions import PermissionMissing, ShopNotActive
from tests.factories import create_category
from tests.factories.seller import ShopWorld, make_world, place, set_shop, staff_context


async def new_product(
    session: AsyncSession, world: ShopWorld, category: str = "home", **fields: Any
) -> SellerProductOut:
    category_id = await create_category(session, category)
    fields.setdefault("variants", [SellerVariantIn(price_poisha=10_000, stock=4)])
    return await get_seller_catalog(session).create_product(
        world.context,
        SellerProductIn(name="Water jug", category_id=category_id, **fields),
    )


async def status_of(session: AsyncSession, product_id: uuid.UUID, status: str) -> None:
    catalog = build_catalog_service(session)
    if status == "active":
        await catalog.set_status(product_id, "pending_review")
    await catalog.set_status(product_id, status)


async def test_create_makes_a_draft_with_sku_and_slug(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    first = await new_product(db_session, world, needs_prescription=True)
    assert first.status == "draft" and first.slug == "water-jug"
    assert not first.needs_prescription and not first.is_medicine  # not a medicine category
    assert first.variants[0].sku.startswith("water-jug-")
    second = await new_product(db_session, world)
    assert second.slug.startswith("water-jug-")
    service = get_seller_catalog(db_session)
    with pytest.raises(DuplicateSku):
        await new_product(
            db_session, world, variants=[SellerVariantIn(sku=first.variants[0].sku, price_poisha=1)]
        )
    with pytest.raises(DuplicateSku):
        await new_product(
            db_session,
            world,
            variants=[SellerVariantIn(sku="same", price_poisha=1) for _ in range(2)],
        )
    with pytest.raises(CategoryNotFound):
        await service.create_product(
            world.context,
            SellerProductIn(
                name="Lost", category_id=uuid.uuid4(), variants=[SellerVariantIn(price_poisha=1)]
            ),
        )


async def test_medicine_category(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    parent = await create_category(db_session, "medicine")
    child = await create_category(db_session, "medicine-tablet", parent_id=parent)
    product = await get_seller_catalog(db_session).create_product(
        world.context,
        SellerProductIn(
            name="Tablet",
            category_id=child,
            needs_prescription=True,
            variants=[SellerVariantIn(price_poisha=1000)],
        ),
    )
    assert product.is_medicine and product.needs_prescription


async def test_list_filters_and_pages_own_products(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    await new_product(db_session, world)
    service = get_seller_catalog(db_session)
    page = await service.list_products(world.context, None, None, 1)
    assert page.next_cursor
    rest = await service.list_products(world.context, None, page.next_cursor, 5)
    assert len(rest.items) == 1 and rest.next_cursor is None
    drafts = await service.list_products(world.context, "draft", None, 5)
    assert [p.name for p in drafts.items] == ["Water jug"]


async def test_what_sends_a_product_back_to_review(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    product = await new_product(db_session, world)
    service = get_seller_catalog(db_session)
    await status_of(db_session, product.id, "active")
    same = await service.update_product(
        world.context,
        product.id,
        SellerProductUpdateIn(name="Water jug", cod=False, attributes=[]),
    )
    assert same.status == "active" and same.cod is False
    price = await service.update_variant(
        world.context, product.id, product.variants[0].id, SellerVariantUpdateIn(price_poisha=9000)
    )
    assert price.status == "active" and price.price_poisha == 9000
    renamed = await service.update_product(
        world.context,
        product.id,
        SellerProductUpdateIn(
            name="Clay jug",
            description="<p>New<script>x</script></p>",
            attributes=[{"name": "Size", "value": "1 L"}],
        ),
    )
    assert renamed.status == "pending_review" and renamed.description == "<p>New</p>"
    assert renamed.attributes[0].value == "1 L"


async def test_a_suspended_shop_edit_takes_the_product_off_sale(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    product = await new_product(db_session, world)
    await status_of(db_session, product.id, "active")
    suspended = staff_context(world.context, products=True)
    suspended = type(suspended)(**{**suspended.__dict__, "shop_status": "suspended"})
    changed = await get_seller_catalog(db_session).update_product(
        suspended, product.id, SellerProductUpdateIn(name="Another name")
    )
    assert changed.status == "archived"


async def test_submit_needs_an_approved_shop_and_a_draft(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    product = await new_product(db_session, world)
    service = get_seller_catalog(db_session)
    await set_shop(db_session, world.context.seller_id, status="in_review")
    with pytest.raises(ShopNotActive):
        await service.submit(world.context, product.id)
    await set_shop(db_session, world.context.seller_id, status="active")
    assert (await service.submit(world.context, product.id)).status == "pending_review"
    with pytest.raises(InvalidStatusChange):
        await service.submit(world.context, product.id)


async def test_variants(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    product = await new_product(db_session, world)
    service = get_seller_catalog(db_session)
    first = product.variants[0]
    with pytest.raises(LastVariant):
        await service.remove_variant(world.context, product.id, first.id)
    two = await service.add_variant(
        world.context,
        product.id,
        SellerVariantIn(name="Big", price_poisha=8000, compare_at_price_poisha=9000),
    )
    big = two.variants[1]
    assert two.price_poisha == 8000
    with pytest.raises(DuplicateSku):
        await service.update_variant(
            world.context, product.id, big.id, SellerVariantUpdateIn(sku=first.sku)
        )
    raised = await service.update_variant(
        world.context, product.id, big.id, SellerVariantUpdateIn(price_poisha=9500, sku="jug-big")
    )
    assert raised.variants[1].compare_at_price_poisha is None  # no longer a discount
    off = await service.remove_variant(world.context, product.id, first.id)
    assert off.variant_count == 1 and off.price_poisha == 9500
    with pytest.raises(VariantNotFound):
        await service.remove_variant(world.context, product.id, uuid.uuid4())
    for _ in range(28):
        await service.add_variant(world.context, product.id, SellerVariantIn(price_poisha=1))

    with pytest.raises(TooMany):
        await service.add_variant(world.context, product.id, SellerVariantIn(price_poisha=1))


async def test_pictures(
    db_session: AsyncSession, task_calls: dict[str, list[tuple[object, ...]]]
) -> None:
    world = await make_world(db_session)
    product = await new_product(db_session, world)
    service = get_seller_catalog(db_session)
    key = f"uploads/{world.context.user.id}/abc.jpg"
    await get_storage().put(key, b"\xff\xd8\xff", "image/jpeg")
    await service.add_image(world.context, product.id, SellerImageIn(key=key))
    catalog = build_catalog_service(db_session)
    for n in range(8):
        await catalog.add_image(product.id, f"images/{n}-800.webp")
    with pytest.raises(TooMany):
        await service.add_image(world.context, product.id, SellerImageIn(key=key))
    images = (await service.get_product(world.context, product.id)).images
    after = await service.remove_image(world.context, product.id, images[0].id)
    assert len(after.images) == 7 and after.image_url
    with pytest.raises(ImageNotFound):
        await service.remove_image(world.context, product.id, uuid.uuid4())


async def test_inventory_low_first_and_never_below_reserved(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    await new_product(db_session, world)  # 4 units
    service = get_seller_catalog(db_session)
    page = await service.inventory(world.context, None, 1)
    assert page.items[0].available == 4 and page.items[0].low and page.next_cursor
    rest = await service.inventory(world.context, page.next_cursor, 5)
    assert [i.available for i in rest.items] == [10]
    await place(db_session, world, qty=3)
    with pytest.raises(BelowReserved):
        await service.set_stock(world.context, world.mine.variant_id, 2, "manual")
    item = await service.set_stock(world.context, world.mine.variant_id, 20, "restock")
    assert (item.stock, item.reserved, item.available) == (20, 3, 17)
    await service.set_stock(world.context, world.mine.variant_id, 20, "manual")  # no change
    moves = (
        await db_session.execute(
            text(
                "SELECT change, reason FROM stock_movements WHERE actor_id = :a AND reason <> "
                "'order_reserved'"
            ),
            {"a": world.context.user.id},
        )
    ).all()
    assert [tuple(m) for m in moves] == [(10, "restock")]
    assert await CatalogRepository(db_session).low_stock_count(world.context.seller_id, 5) == 1
    with pytest.raises(VariantNotFound):
        await service.set_stock(world.context, world.theirs.variant_id, 1, "manual")


async def test_delete_permissions_and_other_shops(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    product = await new_product(db_session, world)
    service = get_seller_catalog(db_session)
    with pytest.raises(PermissionMissing):
        await service.get_product(staff_context(world.context, orders=True), product.id)
    with pytest.raises(ProductNotFound):
        await service.delete_product(world.other, product.id)
    await service.delete_product(world.context, product.id)
    with pytest.raises(ProductNotFound):
        await service.get_product(world.context, product.id)
