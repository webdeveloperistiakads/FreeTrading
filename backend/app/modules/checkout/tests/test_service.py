"""Business rule tests for checkout: the quote, coupons, flash sales and prescriptions."""

import uuid
from datetime import timedelta

import fakeredis
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import events
from app.modules.cart.dependencies import build_cart_service
from app.modules.checkout.dependencies import get_checkout_service
from app.modules.checkout.exceptions import CannotPlace, CartEmpty, TotalChanged
from app.modules.checkout.schemas import PlaceIn, QuoteAddress, QuoteIn
from app.modules.orders.dependencies import build_orders_service
from app.modules.promotions.exceptions import FlashSoldOut
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.service import PromotionsService, flash_counter_key, split_discount
from tests.factories import create_category, create_item, create_user, stock_of
from tests.factories.checkout import Buyer, fill, make_buyer, order


def promotions(session: AsyncSession) -> PromotionsService:
    return PromotionsService(PromotionsRepository(session))


async def flash(session: AsyncSession, buyer: Buyer, *, limit: int = 5, per_user: int = 3) -> None:
    """The kettle at Tk 500 in a running flash sale."""
    await promotions(session).upsert_flash_sale(
        "Flash", timedelta(days=1), [(buyer.shop.first.variant_id, 50_000, limit, 0)]
    )
    await session.execute(text("UPDATE flash_sale_items SET per_user_limit = :n"), {"n": per_user})


async def flash_sold(session: AsyncSession) -> int:
    return int(await session.scalar(text("SELECT sold FROM flash_sale_items")) or 0)


async def quote_of(session: AsyncSession, buyer: Buyer, **data: object):  # type: ignore[no-untyped-def]
    data.setdefault("address_id", buyer.address_id)
    return await get_checkout_service(session).quote(buyer.user_id, QuoteIn.model_validate(data))


async def test_delivery_fee_is_once_per_order_and_follows_the_zone(
    db_session: AsyncSession,
) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    inside = await quote_of(db_session, buyer)
    assert (inside.delivery_fee_poisha, inside.total_poisha) == (6000, 125_000)
    outside = await quote_of(
        db_session,
        buyer,
        address_id=None,
        address=QuoteAddress(district_id=buyer.geo.other_district_id, area="Debidwar"),
    )
    assert (outside.delivery_zone, outside.delivery_fee_poisha) == ("outside_dhaka", 12_000)
    estimate = await quote_of(
        db_session,
        buyer,
        address_id=None,
        address=QuoteAddress(delivery_zone="outside_dhaka"),
    )
    assert estimate.delivery_fee_poisha == 12_000


async def test_only_the_ticked_items(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    cart = build_cart_service(db_session)
    lines = await cart.lines(buyer.user_id)
    checkout = get_checkout_service(db_session)
    quote = await quote_of(db_session, buyer, item_ids=[lines[1].item_id])
    assert quote.total_poisha == 60_000
    await checkout.place(
        buyer.user_id,
        PlaceIn(
            address_id=buyer.address_id,
            expected_total_poisha=60_000,
            item_ids=[lines[1].item_id],
        ),
        uuid.uuid4().hex,
    )
    assert [x.item_id for x in await cart.lines(buyer.user_id)] == [lines[0].item_id]
    with pytest.raises(CartEmpty):  # that item is gone now
        await checkout.place(
            buyer.user_id,
            PlaceIn(
                address_id=buyer.address_id,
                expected_total_poisha=1,
                item_ids=[lines[0].item_id, lines[1].item_id],
            ),
            uuid.uuid4().hex,
        )


async def test_empty_cart(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    with pytest.raises(CartEmpty):
        await quote_of(db_session, buyer)


async def test_a_price_change_is_listed_and_the_old_total_is_refused(
    db_session: AsyncSession,
) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    await db_session.execute(
        text("UPDATE product_variants SET price_poisha = 70000 WHERE id = :id"),
        {"id": buyer.shop.first.variant_id},
    )
    db_session.expire_all()
    quote = await quote_of(db_session, buyer)
    (problem,) = quote.problems
    assert problem.code == "price_changed" and not problem.blocking and quote.can_place
    assert (problem.old_price_poisha, problem.new_price_poisha) == (65_000, 70_000)
    with pytest.raises(TotalChanged) as caught:
        await get_checkout_service(db_session).place(
            buyer.user_id,
            PlaceIn(address_id=buyer.address_id, expected_total_poisha=125_000),
            uuid.uuid4().hex,
        )
    assert caught.value.status_code == 409
    assert caught.value.details["quote"]["total_poisha"] == 130_000


async def test_out_of_stock_and_inactive_block_the_order(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer, (buyer.shop.first.variant_id, 3))
    await db_session.execute(
        text("UPDATE product_variants SET stock = 2 WHERE id = :id"),
        {"id": buyer.shop.first.variant_id},
    )
    db_session.expire_all()
    quote = await quote_of(db_session, buyer)
    assert quote.problems[0].code == "out_of_stock" and quote.problems[0].available == 2
    assert not quote.can_place
    with pytest.raises(CannotPlace) as caught:
        await order(db_session, buyer)
    assert caught.value.code == "out_of_stock"
    await db_session.execute(text("UPDATE sellers SET is_active = false"))
    db_session.expire_all()
    assert (await quote_of(db_session, buyer)).problems[0].code == "inactive"


async def test_prescription_medicine_cannot_be_ordered_yet(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    medicine = await create_item(
        db_session,
        seller_id=buyer.shop.first.seller_id,
        category_id=await create_category(db_session, "medicine"),
        name="Gastrocap 20 mg",
        price_poisha=5000,
        is_medicine=True,
        needs_prescription=True,
    )
    await fill(db_session, buyer, (medicine.variant_id, 1))  # it goes into the cart
    quote = await quote_of(db_session, buyer)
    assert [p.code for p in quote.problems] == ["needs_prescription"] and not quote.can_place
    with pytest.raises(CannotPlace) as caught:
        await order(db_session, buyer)
    assert caught.value.code == "needs_prescription"


async def test_coupon_discount_is_shared_over_the_shops(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    await promotions(db_session).create_coupon("SAVE10", "percent", 10)
    quote = await quote_of(db_session, buyer, coupon_code="save10")
    assert quote.discount_poisha == 11_900 and quote.total_poisha == 113_100
    assert [g.discount_poisha for g in quote.groups] == [6500, 5400]
    assert quote.coupon is not None and quote.coupon.applied
    placed = await order(db_session, buyer, coupon="SAVE10")
    detail = await build_orders_service(db_session).get_order(buyer.user_id, placed.order_number)
    assert detail.discount_poisha == 11_900
    # once per person
    await fill(db_session, buyer)
    again = await quote_of(db_session, buyer, coupon_code="SAVE10")
    assert again.coupon is not None and not again.coupon.applied
    assert again.discount_poisha == 0 and again.problems[0].code == "coupon_invalid"
    with pytest.raises(CannotPlace):
        await order(db_session, buyer, coupon="SAVE10")


@pytest.mark.parametrize(
    ("fields", "words"),
    [
        ({"min_order_poisha": 500_000}, "needs an order of"),
        ({"is_active": False}, "not valid"),
        ({"usage_limit": 0}, "used up"),
        ({"seller_id": "other"}, "does not apply"),
        ({"starts_at": "future"}, "not active yet"),
        ({"ends_at": "past"}, "expired"),
    ],
)
async def test_coupon_rules(
    db_session: AsyncSession, fields: dict[str, object], words: str
) -> None:
    from datetime import UTC, datetime

    from tests.factories import create_seller

    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    if fields.get("seller_id"):
        fields["seller_id"] = await create_seller(db_session, "third-shop")
    if fields.get("starts_at"):
        fields["starts_at"] = datetime.now(UTC) + timedelta(days=1)
    if fields.get("ends_at"):
        fields["ends_at"] = datetime.now(UTC) - timedelta(days=1)
    await promotions(db_session).create_coupon("RULE", "fixed", 10_000, **fields)
    quote = await quote_of(db_session, buyer, coupon_code="RULE")
    assert quote.coupon is not None and words in quote.coupon.message


async def test_unknown_coupon_and_maximum_discount(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    quote = await quote_of(db_session, buyer, coupon_code="NOPE")
    assert quote.coupon is not None and not quote.coupon.applied
    await promotions(db_session).create_coupon("CAPPED", "percent", 50, max_discount_poisha=2000)
    assert (await quote_of(db_session, buyer, coupon_code="CAPPED")).discount_poisha == 2000


def test_split_discount_adds_up_exactly() -> None:
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    shares = split_discount(100, {a: 333, b: 333, c: 334})
    assert sum(shares.values()) == 100
    assert split_discount(0, {a: 5}) == {a: 0}


async def test_flash_price_counter_and_row(
    db_session: AsyncSession, fake_redis: fakeredis.FakeAsyncRedis
) -> None:
    buyer = await make_buyer(db_session)
    await flash(db_session, buyer)
    await fill(db_session, buyer, (buyer.shop.first.variant_id, 2))
    quote = await quote_of(db_session, buyer)
    line = quote.groups[0].lines[0]
    assert (line.unit_price_poisha, line.list_price_poisha) == (50_000, 65_000)
    placed = await order(db_session, buyer)
    assert await flash_sold(db_session) == 2
    item = await db_session.scalar(text("SELECT id FROM flash_sale_items"))
    assert await fake_redis.get(flash_counter_key(item)) == "3"
    # cancelling puts the units back on sale
    await build_orders_service(db_session).cancel(buyer.user_id, placed.order_number, "changed")
    assert await flash_sold(db_session) == 0
    assert await fake_redis.get(flash_counter_key(item)) is None


async def test_flash_per_user_limit_counts_earlier_orders(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await flash(db_session, buyer, per_user=3)
    await fill(db_session, buyer, (buyer.shop.first.variant_id, 2))
    await order(db_session, buyer)
    await fill(db_session, buyer, (buyer.shop.first.variant_id, 2))
    quote = await quote_of(db_session, buyer)
    assert quote.problems[0].code == "flash_limit" and quote.problems[0].available == 1
    with pytest.raises(CannotPlace):
        await order(db_session, buyer)


async def test_flash_more_than_left_is_sold_out(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await flash(db_session, buyer, limit=5)
    await fill(db_session, buyer, (buyer.shop.first.variant_id, 3))
    await db_session.execute(text("UPDATE flash_sale_items SET sold = 4"))
    db_session.expire_all()
    quote = await quote_of(db_session, buyer)
    assert quote.problems[0].code == "sold_out" and quote.problems[0].available == 1


async def test_counter_refuses_before_the_database_and_gives_units_back(
    db_session: AsyncSession, fake_redis: fakeredis.FakeAsyncRedis
) -> None:
    buyer = await make_buyer(db_session)
    await flash(db_session, buyer, limit=5)
    service = promotions(db_session)
    offer = (await service.flash_offers([buyer.shop.first.variant_id]))[buyer.shop.first.variant_id]
    key = flash_counter_key(offer.item_id)
    await fake_redis.set(key, 1)  # others are buying right now
    with pytest.raises(FlashSoldOut):
        await service.reserve_flash(offer, 2)
    assert await fake_redis.get(key) == "1" and await flash_sold(db_session) == 0
    # the row refuses even when the counter wrongly allows it, and the counter is restored
    await fake_redis.set(key, 50)
    await db_session.execute(text("UPDATE flash_sale_items SET sold = 5"))
    with pytest.raises(FlashSoldOut):
        await service.reserve_flash(offer, 1)
    assert await fake_redis.get(key) == "50"


async def test_a_rolled_back_order_returns_the_flash_counter(
    db_session: AsyncSession, fake_redis: fakeredis.FakeAsyncRedis
) -> None:
    buyer = await make_buyer(db_session)
    await flash(db_session, buyer, limit=5)
    service = promotions(db_session)
    offer = (await service.flash_offers([buyer.shop.first.variant_id]))[buyer.shop.first.variant_id]
    pending = events.start_collecting()
    await service.reserve_flash(offer, 2)
    assert await fake_redis.get(flash_counter_key(offer.item_id)) == "3"
    await events.compensate()
    events.discard(pending)
    assert await fake_redis.get(flash_counter_key(offer.item_id)) == "5"


async def test_stock_movement_is_written_for_each_reservation(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer, (buyer.shop.first.variant_id, 2))
    await order(db_session, buyer)
    rows = (
        await db_session.execute(
            text("SELECT change, reason FROM stock_movements WHERE reference_id IS NOT NULL")
        )
    ).all()
    assert [tuple(r) for r in rows] == [(-2, "order_reserved")]
    assert await stock_of(db_session, buyer.shop.first.variant_id) == (10, 2)


async def test_another_persons_address_is_refused(db_session: AsyncSession) -> None:
    from app.modules.users.exceptions import AddressNotFound

    buyer = await make_buyer(db_session)
    stranger = await create_user(db_session)
    await build_cart_service(db_session).add_item(stranger.id, buyer.shop.first.variant_id, 1)
    with pytest.raises(AddressNotFound):
        await get_checkout_service(db_session).quote(
            stranger.id, QuoteIn(address_id=buyer.address_id)
        )
