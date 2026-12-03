"""Business rule tests for orders: the state machine, cancelling, money, tracking."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_context import hash_ip
from app.core.commission import commission_for
from app.core.pagination import CursorPage
from app.modules.orders.dependencies import build_orders_service
from app.modules.orders.exceptions import NotCancellable, OrderNotFound
from app.modules.orders.service import (
    estimated_delivery,
    parcel_letters,
    share_evenly,
)
from app.modules.orders.state_machine import (
    MOVES,
    SELLER_ORDER_STATUSES,
    InvalidStatusMove,
    check_move,
    overall_status,
)
from app.modules.promotions.dependencies import build_promotions_service
from tests.factories import create_user, stock_of
from tests.factories.checkout import Buyer, advance, fill, make_buyer, order

ALLOWED = {
    ("pending", "confirmed"),
    ("confirmed", "packed"),
    ("packed", "handed_to_courier"),
    ("handed_to_courier", "out_for_delivery"),
    ("out_for_delivery", "delivered"),
    ("pending", "cancelled"),
    ("confirmed", "cancelled"),
    ("packed", "cancelled"),
    ("out_for_delivery", "delivery_failed"),
    ("delivery_failed", "returned_to_seller"),
}
TO_DOOR = ("confirmed", "packed", "handed_to_courier", "out_for_delivery")


@pytest.mark.parametrize("current", SELLER_ORDER_STATUSES)
@pytest.mark.parametrize("wanted", SELLER_ORDER_STATUSES)
def test_every_move(current: str, wanted: str) -> None:
    if (current, wanted) in ALLOWED:
        check_move(current, wanted)
    else:
        with pytest.raises(InvalidStatusMove) as caught:
            check_move(current, wanted)
        assert caught.value.status_code == 409 and caught.value.code == "invalid_status_move"


def test_every_status_is_in_the_table() -> None:
    assert set(MOVES) == set(SELLER_ORDER_STATUSES)


@pytest.mark.parametrize(
    ("parcels", "overall"),
    [
        (["pending", "pending"], "pending"),
        (["confirmed", "confirmed"], "confirmed"),
        (["pending", "packed"], "processing"),
        (["handed_to_courier", "pending"], "shipped"),
        (["out_for_delivery", "handed_to_courier"], "out_for_delivery"),
        (["delivered", "pending"], "partially_delivered"),
        (["delivered", "cancelled"], "delivered"),
        (["cancelled", "cancelled"], "cancelled"),
        (["delivery_failed"], "delivery_failed"),
        (["returned_to_seller", "cancelled"], "returned"),
        ([], "pending"),
    ],
)
def test_overall_status(parcels: list[str], overall: str) -> None:
    assert overall_status(parcels) == overall


def test_small_rules() -> None:
    assert [parcel_letters(i) for i in (0, 1, 25, 26)] == ["A", "B", "Z", "AA"]
    assert share_evenly(6000, 3) == [2000, 2000, 2000]
    assert share_evenly(100, 3) == [34, 33, 33]
    assert share_evenly(100, 0) == []
    assert commission_for(65_000, 1000) == 6500
    assert commission_for(5, 1000) == 1  # half a poisha rounds up
    late = datetime(2026, 11, 26, 20, 0, tzinfo=UTC)  # already the 27th in Dhaka
    assert str(estimated_delivery(late, "inside_dhaka")) == "2026-11-29"
    assert str(estimated_delivery(late, "outside_dhaka")) == "2026-12-02"


async def placed(session: AsyncSession) -> tuple[Buyer, str]:
    buyer = await make_buyer(session)
    await fill(session, buyer, (buyer.shop.first.variant_id, 2))
    await fill(session, buyer, (buyer.shop.second.variant_id, 1))
    return buyer, (await order(session, buyer)).order_number


async def test_snapshots_do_not_follow_later_changes(db_session: AsyncSession) -> None:
    buyer, number = await placed(db_session)
    await db_session.execute(text("UPDATE products SET name = 'Renamed'"))
    await db_session.execute(text("UPDATE addresses SET recipient_name = 'Someone Else'"))
    db_session.expire_all()
    detail = await build_orders_service(db_session).get_order(buyer.user_id, number.lower())
    assert detail.address.name == "Rafiq Hasan"
    assert detail.address.district == "Dhaka"
    assert detail.seller_orders[0].items[0].product_name == "Steel kettle"
    assert [p.delivery_fee_poisha for p in detail.seller_orders] == [3000, 3000]
    commissions = (
        await db_session.execute(
            text("SELECT commission_poisha FROM seller_orders ORDER BY number")
        )
    ).scalars()
    assert list(commissions) == [13_000, 5400]


async def test_delivering_collects_the_cash_and_takes_the_stock(db_session: AsyncSession) -> None:
    buyer, number = await placed(db_session)
    service = build_orders_service(db_session)
    await advance(db_session, f"{number}-A", *TO_DOOR, "delivered")
    part = await service.get_order(buyer.user_id, number)
    assert part.status == "partially_delivered"
    assert part.payment is not None and part.payment.status == "pending"
    assert await stock_of(db_session, buyer.shop.first.variant_id) == (8, 0)
    await advance(db_session, f"{number}-B", *TO_DOOR, "delivered")
    done = await service.get_order(buyer.user_id, number)
    assert done.status == "delivered"
    assert done.payment is not None and done.payment.status == "collected"
    assert done.payment.amount_poisha == done.total_poisha == 190_000
    assert (await service.invoice_data(await _order_id(db_session, number))).status == "paid"
    sold = await db_session.scalar(
        text("SELECT sold_count FROM products WHERE id = :id"),
        {"id": buyer.shop.first.product_id},
    )
    assert sold == 2


async def _order_id(session: AsyncSession, number: str) -> uuid.UUID:
    value = await session.scalar(text("SELECT id FROM orders WHERE number = :n"), {"n": number})
    assert isinstance(value, uuid.UUID)
    return value


async def test_a_returned_parcel_goes_back_on_the_shelf(db_session: AsyncSession) -> None:
    buyer, number = await placed(db_session)
    service = build_orders_service(db_session)
    await advance(db_session, f"{number}-A", *TO_DOOR, "delivery_failed", "returned_to_seller")
    assert await stock_of(db_session, buyer.shop.first.variant_id) == (10, 0)
    reason = await db_session.scalar(
        text("SELECT reason FROM stock_movements ORDER BY created_at DESC, change DESC LIMIT 1")
    )
    assert reason in ("order_returned", "order_reserved")
    await advance(db_session, f"{number}-B", *TO_DOOR, "delivered")
    detail = await service.get_order(buyer.user_id, number)
    # only the parcel that arrived is paid for: its goods and its own half of the delivery fee
    assert detail.payment is not None and detail.payment.amount_poisha == 57_000


async def test_everything_returned_collects_nothing(db_session: AsyncSession) -> None:
    buyer, number = await placed(db_session)
    for parcel in ("A", "B"):
        await advance(
            db_session, f"{number}-{parcel}", *TO_DOOR, "delivery_failed", "returned_to_seller"
        )
    detail = await build_orders_service(db_session).get_order(buyer.user_id, number)
    assert detail.status == "returned"
    assert detail.payment is not None and detail.payment.status == "failed"


async def test_cancel_the_whole_order(db_session: AsyncSession) -> None:
    buyer, number = await placed(db_session)
    service = build_orders_service(db_session)
    detail = await service.cancel(buyer.user_id, number, "Changed my mind")
    assert detail.status == "cancelled" and not detail.can_cancel
    assert detail.total_poisha == 190_000  # kept as the record of what was ordered
    assert detail.payment is not None and detail.payment.status == "failed"
    assert detail.seller_orders[0].cancelled_reason == "Changed my mind"
    assert [e.status for e in detail.seller_orders[0].timeline] == ["pending", "cancelled"]
    for variant in (buyer.shop.first.variant_id, buyer.shop.second.variant_id):
        assert await stock_of(db_session, variant) == (10, 0)
    with pytest.raises(NotCancellable):
        await service.cancel(buyer.user_id, number, "again")
    data = await service.invoice_data(await _order_id(db_session, number))
    assert data.status == "cancelled" and len(data.lines) == 2


async def test_no_cancel_once_the_courier_has_it(db_session: AsyncSession) -> None:
    buyer, number = await placed(db_session)
    service = build_orders_service(db_session)
    await advance(db_session, f"{number}-A", "confirmed", "packed", "handed_to_courier")
    with pytest.raises(NotCancellable):
        await service.cancel(buyer.user_id, number, "too late")
    with pytest.raises(NotCancellable):
        await service.cancel(buyer.user_id, number, "too late", f"{number}-A")
    detail = await service.cancel(buyer.user_id, number, "other one", f"{number}-B")
    assert detail.seller_orders[1].status == "cancelled"
    with pytest.raises(NotCancellable):
        await service.cancel(buyer.user_id, number, "again", f"{number}-B")
    with pytest.raises(OrderNotFound):
        await service.cancel(buyer.user_id, number, "no such parcel", f"{number}-Z")
    # the whole fee now sits on the parcel that is left
    assert detail.seller_orders[0].delivery_fee_poisha == 6000


async def test_cancelling_the_last_part_releases_the_voucher(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    promotions = build_promotions_service(db_session)
    await promotions.create_coupon("ONCE", "fixed", 11_900)
    number = (await order(db_session, buyer, coupon="ONCE")).order_number
    service = build_orders_service(db_session)
    part = await service.cancel(buyer.user_id, number, "one parcel", f"{number}-A")
    assert (part.discount_poisha, part.total_poisha) == (5400, 54_000 + 6000 - 5400)
    count = text("SELECT count(*) FROM coupon_redemptions")
    assert await db_session.scalar(count) == 1
    await service.cancel(buyer.user_id, number, "the rest")
    assert await db_session.scalar(count) == 0


async def test_other_people_cannot_see_or_cancel(db_session: AsyncSession) -> None:
    _, number = await placed(db_session)
    stranger = await create_user(db_session)
    service = build_orders_service(db_session)
    with pytest.raises(OrderNotFound):
        await service.get_order(stranger.id, number)
    with pytest.raises(OrderNotFound):
        await service.cancel(stranger.id, number, "not mine")
    with pytest.raises(OrderNotFound):
        await service.invoice_link(stranger.id, number)
    assert (await service.list_orders(stranger.id, None, 20)).items == []


async def test_list_is_newest_first_with_a_cursor(db_session: AsyncSession) -> None:
    buyer, first = await placed(db_session)
    await fill(db_session, buyer, (buyer.shop.second.variant_id, 1))
    second = (await order(db_session, buyer)).order_number
    service = build_orders_service(db_session)
    page: CursorPage = await service.list_orders(buyer.user_id, None, 1)  # type: ignore[type-arg]
    assert [o.number for o in page.items] == [second] and page.next_cursor
    rest = await service.list_orders(buyer.user_id, page.next_cursor, 1)
    assert [o.number for o in rest.items] == [first] and rest.next_cursor is None
    assert rest.items[0].item_count == 3 and rest.items[0].parcel_count == 2


async def test_track_needs_both_and_shows_the_courier_only_after_handover(
    db_session: AsyncSession,
) -> None:
    _, number = await placed(db_session)
    service = build_orders_service(db_session)
    for wrong in ((number, "01799999999"), ("FT-000000-0000", "01712345678"), (number, "123")):
        with pytest.raises(OrderNotFound):
            await service.track(*wrong)
    await service.move_status(
        f"{number}-A", "confirmed", actor_type="system", courier_name="Pathao", tracking_code="PT1"
    )
    before = await service.track(number, "+8801712345678")
    assert before.shipments[0].tracking_code is None
    await advance(db_session, f"{number}-A", "packed", "handed_to_courier")
    after = await service.track(number, "01712345678")
    assert (after.shipments[0].courier_name, after.shipments[0].tracking_code) == ("Pathao", "PT1")


async def test_moves_write_events_and_admin_moves_are_audited(db_session: AsyncSession) -> None:
    buyer, number = await placed(db_session)
    admin = await create_user(db_session)
    service = build_orders_service(db_session)
    detail = await service.move_status(
        f"{number}-A", "confirmed", actor_type="admin", actor_id=admin.id, ip="10.0.0.1"
    )
    assert [e.status for e in detail.seller_orders[0].timeline] == ["pending", "confirmed"]
    audit = (
        await db_session.execute(
            text("SELECT actor_user_id, ip, ip_hash, before, after FROM audit_logs")
        )
    ).one()
    assert audit.actor_user_id == admin.id
    assert audit.ip is None and audit.ip_hash == hash_ip("10.0.0.1")
    assert audit.before == {"status": "pending"} and audit.after["status"] == "confirmed"
    with pytest.raises(InvalidStatusMove):
        await service.move_status(f"{number}-A", "delivered", actor_type="system")
    with pytest.raises(OrderNotFound):
        await service.move_status("FT-000000-0000-A", "confirmed", actor_type="system")
