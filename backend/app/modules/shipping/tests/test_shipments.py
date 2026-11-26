"""Courier bookings, labels and tracking."""

from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import events
from app.integrations.couriers.base import CourierUpdate
from app.integrations.couriers.fake import FakeCourier
from app.integrations.pdf import set_pdf_renderer
from app.integrations.pdf.base import PdfRenderer, PdfRenderError
from app.modules.orders.dependencies import build_orders_service
from app.modules.orders.exceptions import OrderNotFound
from app.modules.orders.service import courier_steps
from app.modules.sellers.exceptions import PermissionMissing
from app.modules.shipping.dependencies import build_shipments_service
from app.modules.shipping.exceptions import (
    AlreadyBooked,
    LabelUnavailable,
    NotReadyToBook,
    PickupAddressMissing,
    ShipmentNotFound,
)
from tests.factories.checkout import advance
from tests.factories.seller import booked, make_world, one, packed, place, set_shop, staff_context

PARCEL_SHIPMENT = (
    "SELECT s.{column} FROM shipments s JOIN seller_orders o ON o.id = s.seller_order_id "
    "WHERE o.number = :n"
)


async def value(session: AsyncSession, number: str, column: str) -> Any:
    return await one(session, PARCEL_SHIPMENT.format(column=column), n=number)


async def status(session: AsyncSession, number: str) -> Any:
    return await one(session, "SELECT status FROM seller_orders WHERE number = :n", n=number)


@pytest.mark.parametrize(
    ("current", "courier", "moves"),
    [
        ("packed", "picked", ["handed_to_courier"]),
        ("packed", "in_transit", ["handed_to_courier"]),
        ("packed", "delivered", ["handed_to_courier", "out_for_delivery", "delivered"]),
        ("handed_to_courier", "out_for_delivery", ["out_for_delivery"]),
        ("out_for_delivery", "picked", []),  # an old message
        ("out_for_delivery", "delivered", ["delivered"]),
        ("packed", "failed", ["handed_to_courier", "out_for_delivery", "delivery_failed"]),
        ("out_for_delivery", "returned", ["delivery_failed", "returned_to_seller"]),
        ("delivery_failed", "returned", ["returned_to_seller"]),
        ("delivery_failed", "delivered", []),
        ("delivery_failed", "failed", []),
        ("delivered", "returned", []),
        ("cancelled", "delivered", []),
        ("pending", "picked", []),
        ("confirmed", "delivered", []),
        ("packed", "something", []),
    ],
)
def test_courier_steps(current: str, courier: str, moves: list[str]) -> None:
    assert courier_steps(current, courier) == moves


async def test_booking_rules(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    mine, theirs = await place(db_session, world, qty=2)
    shipments = build_shipments_service(db_session)
    with pytest.raises(NotReadyToBook):
        await shipments.book(world.context, mine, "pathao")
    await advance(db_session, mine, "confirmed", "packed")
    with pytest.raises(OrderNotFound):
        await shipments.book(world.context, theirs, "pathao")
    with pytest.raises(PermissionMissing):
        await shipments.book(staff_context(world.context, products=True), mine, "pathao")
    await set_shop(db_session, world.context.seller_id, pickup_area=None)
    with pytest.raises(PickupAddressMissing):
        await shipments.book(world.context, mine, "pathao")
    await set_shop(db_session, world.context.seller_id, pickup_area="Mirpur")
    made = await shipments.book(world.context, mine, "steadfast", note="Fragile")
    assert made.status == "booking" and made.weight_grams == 1000  # 500 g each when unknown
    assert made.cod_amount_poisha == 130_000 + 3000
    with pytest.raises(AlreadyBooked):
        await shipments.book(world.context, mine, "redx")


async def test_a_booking_is_claimed_once_and_recorded(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    number = await packed(db_session, world)
    shipments = build_shipments_service(db_session)
    await shipments.book(world.context, number, "pathao", weight_grams=750)
    shipment_id = await value(db_session, number, "id")
    request = await shipments.claim_booking(shipment_id)
    assert request is not None and request.reference == number
    assert request.pickup.area == "Mirpur" and request.weight_grams == 750
    assert await shipments.claim_booking(shipment_id) is None
    assert await shipments.courier_of(shipment_id) == "pathao"
    await shipments.record_booking_failure(shipment_id, "The courier said no")
    assert await value(db_session, number, "error") == "The courier said no"
    # a failed booking can be sent again, to another courier
    await shipments.book(world.context, number, "redx")
    assert await value(db_session, number, "courier") == "redx"
    request = await shipments.claim_booking(shipment_id)
    assert request is not None
    booking = await FakeCourier("redx").book(request)
    await shipments.record_booking(shipment_id, booking)
    summary = await shipments.summary(world.context.seller_id, number)
    assert summary is not None and summary.status == "booked" and summary.has_label
    # the order does not move until the courier has the parcel
    assert await status(db_session, number) == "packed"
    detail = await build_orders_service(db_session).seller_get(world.context, number)
    assert detail.tracking_code is None  # shown once shipped


async def test_a_cancelled_parcel_withdraws_the_booking(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    number = await booked(db_session, world)
    parcel_id = await one(db_session, "SELECT id FROM seller_orders WHERE number = :n", n=number)
    await build_orders_service(db_session).seller_move(world.context, number, "cancel", "broken")
    shipments = build_shipments_service(db_session)
    assert await shipments.cancel_for_parcel(parcel_id) is True
    assert await value(db_session, number, "status") == "cancelled"
    assert FakeCourier.cancelled == [await value(db_session, number, "tracking_code")]
    assert await shipments.cancel_for_parcel(parcel_id) is False


async def test_cancel_between_booking_and_claim(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    number = await packed(db_session, world)
    shipments = build_shipments_service(db_session)
    await shipments.book(world.context, number, "pathao")
    await advance(db_session, number, "cancelled")
    assert await shipments.claim_booking(await value(db_session, number, "id")) is None
    assert await value(db_session, number, "status") == "cancelled"


async def test_updates_move_the_order_and_never_go_back(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    from app.modules.orders.events import register_event_handlers

    register_event_handlers()
    world = await make_world(db_session)
    number = await booked(db_session, world)
    code = str(await value(db_session, number, "tracking_code"))
    shipments = build_shipments_service(db_session)
    sms_outbox.clear()

    async def say(courier_status: str | None) -> list[str]:
        pending = events.start_collecting()
        moves = await shipments.apply_update(
            "pathao",
            CourierUpdate(status=courier_status, provider_status="x", tracking_code=code),
        )
        await events.flush(pending)
        return moves

    assert await say(None) == []
    assert await say("picked") == ["handed_to_courier"]
    assert await say("out_for_delivery") == ["out_for_delivery"]
    assert await say("picked") == []
    assert await value(db_session, number, "status") == "out_for_delivery"
    assert await say("delivered") == ["delivered"]
    texts = [t for _, t in sms_outbox]
    assert len(texts) == 3 and code in texts[0] and "Pathao" in texts[0]
    assert "cash ready" in texts[1] and "was delivered" in texts[2]
    assert await one(db_session, "SELECT count(*) FROM shipment_events") == 5
    with pytest.raises(ShipmentNotFound):
        await shipments.apply_update(
            "redx", CourierUpdate(status="picked", provider_status="x", tracking_code=code)
        )
    with pytest.raises(ShipmentNotFound):
        await shipments.apply_update("pathao", CourierUpdate(status="picked", provider_status="x"))


async def test_polling_looks_only_at_quiet_open_parcels(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    number = await booked(db_session, world)
    shipments = build_shipments_service(db_session)
    assert await shipments.stale_shipments() == []
    await db_session.execute(
        text("UPDATE shipments SET last_update_at = now() - interval '7 hours'")
    )
    ((courier, _, tracking),) = await shipments.stale_shipments()
    assert courier == "pathao" and tracking == await value(db_session, number, "tracking_code")


async def test_label(db_session: AsyncSession, fake_pdf: list[str]) -> None:
    world = await make_world(db_session)
    number = await packed(db_session, world)
    shipments = build_shipments_service(db_session)
    with pytest.raises(LabelUnavailable):
        await shipments.label_link(world.context, number)
    await shipments.book(world.context, number, "manual")
    first = await shipments.label_link(world.context, number)
    assert (await shipments.label_link(world.context, number)).url.split("?")[0] == first.url.split(
        "?"
    )[0]
    assert len(fake_pdf) == 1 and "House 3, Road 5" in fake_pdf[0]

    class Broken(PdfRenderer):
        async def render(self, html: str) -> bytes:
            raise PdfRenderError("no")

    set_pdf_renderer(Broken())
    await db_session.execute(text("UPDATE shipments SET label_key = NULL"))
    with pytest.raises(LabelUnavailable):
        await shipments.label_link(world.context, number)
    with pytest.raises(ShipmentNotFound):
        import uuid

        await shipments.courier_of(uuid.uuid4())
