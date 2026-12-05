"""Phase 5 follow-ups: late delivery messages, skipped steps, failed bookings, cash per parcel."""

import logging

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.couriers.base import CourierUpdate
from app.modules.orders.dependencies import build_orders_service
from app.modules.shipping.dependencies import build_shipments_service
from tests.factories.checkout import advance
from tests.factories.seller import booked, make_world, one, packed, place

STATUS = "SELECT status FROM seller_orders WHERE number = :n"
CASH = "SELECT cash_collected_poisha FROM seller_orders WHERE number = :n"
PAYMENT = "SELECT p.{column} FROM payments p JOIN orders o ON o.id = p.order_id WHERE o.number = :n"


async def say(session: AsyncSession, number: str, status: str) -> list[str]:
    code = await one(
        session,
        "SELECT s.tracking_code FROM shipments s JOIN seller_orders o ON "
        "o.id = s.seller_order_id WHERE o.number = :n",
        n=number,
    )
    return await build_shipments_service(session).apply_update(
        "pathao", CourierUpdate(status=status, provider_status=status, tracking_code=code)
    )


async def test_skipped_steps_are_filled_in(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    number = await booked(db_session, world)
    assert await say(db_session, number, "delivered") == [
        "handed_to_courier",
        "out_for_delivery",
        "delivered",
    ]
    history = await one(
        db_session,
        "SELECT string_agg(e.to_status, ',' ORDER BY e.created_at) FROM order_status_events e "
        "JOIN seller_orders o ON o.id = e.seller_order_id WHERE o.number = :n",
        n=number,
    )
    assert history.endswith("packed,handed_to_courier,out_for_delivery,delivered")


async def test_delivered_after_failed_is_ignored_and_logged(
    db_session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    world = await make_world(db_session)
    number = await booked(db_session, world)
    await say(db_session, number, "failed")
    with caplog.at_level(logging.WARNING, logger="freya.orders"):
        assert await say(db_session, number, "delivered") == []
    assert await one(db_session, STATUS, n=number) == "delivery_failed"
    assert await one(db_session, CASH, n=number) is None
    assert "delivered after the delivery failed" in caplog.text


async def test_cash_is_collected_parcel_by_parcel(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    mine, theirs = await place(db_session, world, qty=2)
    order = mine[:-2]
    # kettle 2 x Tk 650, lamp Tk 400 (see create_shop); one Tk 60 fee split 30 + 30
    await advance(
        db_session,
        mine,
        "confirmed",
        "packed",
        "handed_to_courier",
        "out_for_delivery",
        "delivered",
    )
    first = await one(db_session, CASH, n=mine)
    assert first == 130_000 + 3_000
    assert await one(db_session, CASH, n=theirs) is None
    assert await one(db_session, PAYMENT.format(column="status"), n=order) == "pending"
    await advance(
        db_session,
        theirs,
        "confirmed",
        "packed",
        "handed_to_courier",
        "out_for_delivery",
        "delivered",
    )
    second = await one(db_session, CASH, n=theirs)
    assert await one(db_session, PAYMENT.format(column="status"), n=order) == "collected"
    assert await one(db_session, PAYMENT.format(column="amount_poisha"), n=order) == first + second
    paid = await one(db_session, "SELECT payment_status FROM orders WHERE number = :n", n=order)
    assert paid == "paid"


async def test_a_returned_parcel_is_never_collected(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    mine, theirs = await place(db_session, world)
    order = mine[:-2]
    await advance(
        db_session,
        mine,
        "confirmed",
        "packed",
        "handed_to_courier",
        "out_for_delivery",
        "delivered",
    )
    await advance(
        db_session,
        theirs,
        "confirmed",
        "packed",
        "handed_to_courier",
        "out_for_delivery",
        "delivery_failed",
        "returned_to_seller",
    )
    assert await one(db_session, CASH, n=theirs) is None
    assert await one(db_session, PAYMENT.format(column="amount_poisha"), n=order) == (
        await one(db_session, CASH, n=mine)
    )


async def test_a_delivered_parcel_keeps_its_fee_when_another_is_cancelled(
    db_session: AsyncSession,
) -> None:
    world = await make_world(db_session)
    mine, theirs = await place(db_session, world)
    await advance(
        db_session,
        mine,
        "confirmed",
        "packed",
        "handed_to_courier",
        "out_for_delivery",
        "delivered",
    )
    await advance(db_session, theirs, "cancelled")
    fee = await one(
        db_session, "SELECT delivery_fee_poisha FROM seller_orders WHERE number = :n", n=mine
    )
    assert fee == 3_000
    amount = await one(db_session, PAYMENT.format(column="amount_poisha"), n=mine[:-2])
    assert amount == await one(db_session, CASH, n=mine)


async def failed_messages(session: AsyncSession) -> list[str]:
    rows = await session.execute(
        text("SELECT payload::text FROM notifications WHERE template = 'seller_booking_failed'")
    )
    return list(rows.scalars())


async def test_a_failed_booking_tells_the_shop_and_can_be_retried(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    world = await make_world(db_session)
    number = await packed(db_session, world)
    shipments = build_shipments_service(db_session)
    await shipments.book(world.context, number, "pathao")
    shipment_id = await one(db_session, "SELECT id FROM shipments")
    await shipments.claim_booking(shipment_id)
    sms_outbox.clear()
    await shipments.record_booking_failure(shipment_id, "Request timed out.")
    ((message,),) = [(m,) for m in await failed_messages(db_session)]
    assert number in message and "Retry booking" in message
    assert sms_outbox == []
    await shipments.record_booking_failure(shipment_id, "again")  # already failed: one message
    assert len(await failed_messages(db_session)) == 1
    again = await shipments.book(world.context, number, "pathao")
    assert again.status == "booking"


async def test_a_booking_without_an_answer_fails_and_is_not_resent(
    db_session: AsyncSession, task_calls: dict[str, list[tuple[object, ...]]]
) -> None:
    world = await make_world(db_session)
    number = await packed(db_session, world)
    shipments = build_shipments_service(db_session)
    await shipments.book(world.context, number, "redx")
    shipment_id = await one(db_session, "SELECT id FROM shipments")
    await shipments.claim_booking(shipment_id)
    assert await shipments.fail_stuck_bookings() == 0
    await db_session.execute(
        text("UPDATE shipments SET last_update_at = now() - interval '20 minutes'")
    )
    queued = len(task_calls["book"])
    assert await shipments.fail_stuck_bookings() == 1
    assert await one(db_session, "SELECT status FROM shipments") == "booking_failed"
    assert len(task_calls["book"]) == queued
    assert await failed_messages(db_session)
    detail = await build_orders_service(db_session).seller_get(world.context, number)
    assert "book_courier" in detail.actions and detail.cash_collected_at is None
