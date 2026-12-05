"""Business rule tests for cart."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cart.dependencies import build_cart_service
from app.modules.cart.exceptions import (
    CartItemNotFound,
    ItemInactive,
    NotEnoughStock,
    QuantityLimit,
    VariantNotFound,
)
from app.modules.catalog.dependencies import build_catalog_service
from tests.factories.checkout import fill, make_buyer


async def test_items_are_grouped_by_shop_with_a_subtotal(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer, (buyer.shop.first.variant_id, 2))
    await fill(db_session, buyer, (buyer.shop.second.variant_id, 1))
    cart = await build_cart_service(db_session).view(buyer.user_id)
    assert [g.seller_slug for g in cart.groups] == ["kettle-house", "lamp-corner"]
    assert cart.item_count == 3
    assert cart.subtotal_poisha == 184_000 and cart.subtotal_display == "Tk 1,840"


async def test_adding_again_increases_the_quantity(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    kettle = buyer.shop.first.variant_id
    await fill(db_session, buyer, (kettle, 2))
    await fill(db_session, buyer, (kettle, 3))
    cart = await build_cart_service(db_session).view(buyer.user_id)
    assert cart.item_count == 5 and len(cart.groups[0].items) == 1


async def test_add_checks_stock_limit_and_existence(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session, stock=3)
    service = build_cart_service(db_session)
    kettle = buyer.shop.first.variant_id
    with pytest.raises(NotEnoughStock):
        await service.add_item(buyer.user_id, kettle, 4)
    with pytest.raises(QuantityLimit):
        await service.add_item(buyer.user_id, kettle, 11)
    with pytest.raises(VariantNotFound):
        await service.add_item(buyer.user_id, uuid.uuid4(), 1)
    await build_catalog_service(db_session).set_status(buyer.shop.first.product_id, "archived")
    with pytest.raises(ItemInactive):
        await service.add_item(buyer.user_id, kettle, 1)


async def test_warnings_for_price_stock_and_inactive(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer, (buyer.shop.first.variant_id, 3))
    await fill(db_session, buyer, (buyer.shop.second.variant_id, 1))
    await db_session.execute(
        text("UPDATE product_variants SET price_poisha = 70000, stock = 1 WHERE id = :id"),
        {"id": buyer.shop.first.variant_id},
    )
    await build_catalog_service(db_session).set_status(buyer.shop.second.product_id, "archived")
    db_session.expire_all()
    cart = await build_cart_service(db_session).view(buyer.user_id)
    kettle, lamp = cart.groups[0].items[0], cart.groups[1].items[0]
    assert {w.code for w in kettle.warnings} == {"out_of_stock", "price_changed"}
    assert kettle.max_qty == 1 and kettle.unit_price_poisha == 70_000
    assert [w.code for w in lamp.warnings] == ["inactive"] and lamp.max_qty == 0


async def test_change_remove_and_clear(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session, stock=5)
    await fill(db_session, buyer)
    service = build_cart_service(db_session)
    first = (await service.view(buyer.user_id)).groups[0].items[0]
    assert (await service.set_quantity(buyer.user_id, first.id, 4)).item_count == 5
    with pytest.raises(NotEnoughStock):
        await service.set_quantity(buyer.user_id, first.id, 6)
    assert (await service.set_quantity(buyer.user_id, first.id, 1)).item_count == 2
    assert (await service.remove_item(buyer.user_id, first.id)).item_count == 1
    with pytest.raises(CartItemNotFound):
        await service.remove_item(buyer.user_id, first.id)
    with pytest.raises(CartItemNotFound):
        await service.set_quantity(buyer.user_id, first.id, 1)
    assert (await service.clear(buyer.user_id)).groups == []


async def test_one_person_cannot_touch_another_cart(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    service = build_cart_service(db_session)
    item = (await service.view(buyer.user_id)).groups[0].items[0]
    from tests.factories import create_user

    stranger = await create_user(db_session)
    with pytest.raises(CartItemNotFound):
        await service.remove_item(stranger.id, item.id)


async def test_carts_untouched_for_30_days_are_emptied(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    service = build_cart_service(db_session)
    assert await service.expire_old_carts(datetime.now(UTC) + timedelta(days=29)) == 0
    assert await service.expire_old_carts(datetime.now(UTC) + timedelta(days=31)) == 2
    assert (await service.view(buyer.user_id)).item_count == 0
