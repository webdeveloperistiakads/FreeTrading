"""Business rule tests for return requests (the Phase 6 refunds are tested in tests/).

Phase: 7
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.couriers.fake import FakeCourier
from app.modules.returns import requests_service as module
from app.modules.returns.dependencies import build_return_requests, build_returns_service
from app.modules.returns.events import register_event_handlers
from app.modules.returns.exceptions import (
    ItemNotDelivered,
    NotReturnable,
    PhotosRequired,
    QtyNotAvailable,
    RefundOfReturn,
    ReturnNotFound,
    SellerStillDeciding,
    SellerTimeOver,
    WindowClosed,
    WrongReturnState,
)
from app.modules.returns.schemas import PhotoUploadIn, ReturnDetail, ReturnIn, ReturnItemIn
from app.modules.sellers.exceptions import PermissionMissing
from tests.factories import stock_of
from tests.factories.money import entries, placed, staff
from tests.factories.phase7 import put, received_parcel
from tests.factories.seller import ShopWorld, make_world, one, set_shop, staff_context

DELIVERED = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)


def at(days: float) -> datetime:
    return DELIVERED + timedelta(days=days)


@pytest.fixture
def now(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    """The module's clock: now[0] = ..."""
    clock = [at(1)]
    monkeypatch.setattr(module, "utcnow", lambda: clock[0])
    return clock


async def world_with_parcel(
    session: AsyncSession, qty: int = 1
) -> tuple[ShopWorld, str, uuid.UUID]:
    world = await make_world(session)
    number, item = await received_parcel(session, world, qty=qty, at=DELIVERED)
    return world, number, item


async def photo(session: AsyncSession, user_id: uuid.UUID) -> str:
    link = await build_return_requests(session).upload_url(
        user_id, PhotoUploadIn(content_type="image/jpeg", size_bytes=900)
    )
    return await put(link.key)


async def ask(
    session: AsyncSession,
    world: ShopWorld,
    number: str,
    item: uuid.UUID,
    *,
    qty: int = 1,
    reason: str = "not_as_described",
    **extra: object,
) -> ReturnDetail:
    return await build_return_requests(session).create(
        world.buyer.user_id,
        ReturnIn(
            seller_order_number=number,
            items=[ReturnItemIn(order_item_id=item, qty=qty)],
            reason=reason,
            **extra,
        ),
        uuid.uuid4().hex,
    )


async def back_date(session: AsyncSession, number: str, when: datetime) -> None:
    await session.execute(
        text("UPDATE return_requests SET created_at = :t WHERE number = :n"),
        {"t": when, "n": number},
    )
    session.expire_all()


@pytest.mark.parametrize("day", [0, 1, 7])
async def test_inside_the_window(db_session: AsyncSession, now: list[datetime], day: int) -> None:
    world, number, item = await world_with_parcel(db_session)
    now[0] = at(day)
    made = await ask(db_session, world, number, item)
    assert made.status == "requested" and made.number.startswith("FT-R-")
    assert len(made.number) == 11


async def test_day_eight_is_refused(db_session: AsyncSession, now: list[datetime]) -> None:
    world, number, item = await world_with_parcel(db_session)
    service = build_return_requests(db_session)
    now[0] = at(7)
    assert [r.order_item_id for r in await service.returnable(world.buyer.user_id)] == [item]
    now[0] = at(8)
    assert await service.returnable(world.buyer.user_id) == []
    with pytest.raises(WindowClosed):
        await ask(db_session, world, number, item)


async def test_a_change_of_mind_follows_the_product_promise(
    db_session: AsyncSession, now: list[datetime]
) -> None:
    world, number, item = await world_with_parcel(db_session)
    await db_session.execute(
        text("UPDATE order_items SET return_days = 3 WHERE id = :i"), {"i": item}
    )
    db_session.expire_all()
    now[0] = at(4)
    (row,) = await build_return_requests(db_session).returnable(world.buyer.user_id)
    assert row.last_day_for_change_of_mind is None and row.last_day_for_faults is not None
    with pytest.raises(WindowClosed):
        await ask(db_session, world, number, item, reason="changed_mind")
    await db_session.execute(
        text("UPDATE order_items SET return_days = 0 WHERE id = :i"), {"i": item}
    )
    db_session.expire_all()
    with pytest.raises(NotReturnable):
        await ask(db_session, world, number, item, reason="size_issue")
    assert await ask(db_session, world, number, item, reason="not_as_described")


async def test_only_my_delivered_items(db_session: AsyncSession, now: list[datetime]) -> None:
    world, number, item = await world_with_parcel(db_session)
    on_the_way = await placed(db_session, world)
    waiting = await one(
        db_session,
        "SELECT i.id FROM order_items i JOIN seller_orders s ON s.id = i.seller_order_id "
        "WHERE s.number = :n",
        n=on_the_way,
    )
    for parcel, wanted in (
        (on_the_way, waiting),
        (number, uuid.uuid4()),
        ("FT-NOPE-A", item),
    ):
        with pytest.raises(ItemNotDelivered):
            await ask(db_session, world, parcel, wanted)
    with pytest.raises(ItemNotDelivered):
        await build_return_requests(db_session).create(
            world.owner_id,
            ReturnIn(
                seller_order_number=number,
                items=[ReturnItemIn(order_item_id=item, qty=1)],
                reason="changed_mind",
            ),
            uuid.uuid4().hex,
        )


@pytest.mark.parametrize("reason", ["damaged", "wrong_item"])
async def test_faults_need_photos(
    db_session: AsyncSession, now: list[datetime], reason: str
) -> None:
    world, number, item = await world_with_parcel(db_session)
    with pytest.raises(PhotosRequired):
        await ask(db_session, world, number, item, reason=reason)
    key = await photo(db_session, world.buyer.user_id)
    made = await ask(db_session, world, number, item, reason=reason, photo_keys=[key])
    assert made.photo_count == 1 and "expires=300" in made.photo_urls[0]


async def test_medicine_only_when_damaged(db_session: AsyncSession, now: list[datetime]) -> None:
    world, number, item = await world_with_parcel(db_session)
    await db_session.execute(
        text("UPDATE products SET is_medicine = true WHERE id = :p"), {"p": world.mine.product_id}
    )
    db_session.expire_all()
    (row,) = await build_return_requests(db_session).returnable(world.buyer.user_id)
    assert row.is_medicine and row.last_day_for_change_of_mind is None
    for reason in ("changed_mind", "wrong_item", "not_as_described"):
        keys = [await photo(db_session, world.buyer.user_id)]
        with pytest.raises(NotReturnable):
            await ask(db_session, world, number, item, reason=reason, photo_keys=keys)
    keys = [await photo(db_session, world.buyer.user_id)]
    assert await ask(db_session, world, number, item, reason="damaged", photo_keys=keys)


async def test_units_are_returned_once(db_session: AsyncSession, now: list[datetime]) -> None:
    world, number, item = await world_with_parcel(db_session, qty=3)
    first = await ask(db_session, world, number, item, qty=2)
    with pytest.raises(QtyNotAvailable):
        await ask(db_session, world, number, item, qty=2)
    # a rejected return frees its units
    await build_return_requests(db_session).seller_decide(
        world.context, first.number, False, "Used"
    )
    assert await ask(db_session, world, number, item, qty=3)
    with pytest.raises(QtyNotAvailable):
        await ask(db_session, world, number, item)
    assert await build_return_requests(db_session).returnable(world.buyer.user_id) == []


async def test_the_same_key_makes_one_return(db_session: AsyncSession, now: list[datetime]) -> None:
    world, number, item = await world_with_parcel(db_session, qty=2)
    data = ReturnIn(
        seller_order_number=number,
        items=[ReturnItemIn(order_item_id=item, qty=1)],
        reason="changed_mind",
    )
    service = build_return_requests(db_session)
    first = await service.create(world.buyer.user_id, data, "key-12345678")
    second = await service.create(world.buyer.user_id, data, "key-12345678")
    assert first.number == second.number
    assert await one(db_session, "SELECT count(*) FROM return_requests") == 1


async def test_who_decides_and_when(db_session: AsyncSession, now: list[datetime]) -> None:
    world, number, item = await world_with_parcel(db_session)
    made = await ask(db_session, world, number, item)
    service = build_return_requests(db_session)
    admin = await staff(db_session)
    await back_date(db_session, made.number, at(1))
    now[0] = at(1) + timedelta(hours=47)
    assert (await service.seller_get(world.context, made.number)).can_approve
    assert not (await service.admin_get(made.number)).can_approve
    with pytest.raises(SellerStillDeciding):
        await service.admin_decide(made.number, admin, True)
    assert (await service.admin_list(None, True, None, 20)).items == []
    now[0] = at(1) + timedelta(hours=49)
    with pytest.raises(SellerTimeOver):
        await service.seller_decide(world.context, made.number, True)
    assert (await service.admin_get(made.number)).can_approve
    assert [r.number for r in (await service.admin_list(None, True, None, 20)).items] == [
        made.number
    ]
    done = await service.admin_decide(made.number, admin, False, "Opened and used")
    assert done.status == "rejected" and done.decision_reason == "Opened and used"
    with pytest.raises(WrongReturnState):
        await service.admin_decide(made.number, admin, True)
    with pytest.raises(WrongReturnState):
        await service.admin_receive(made.number, admin)


async def test_shops_see_only_their_own(db_session: AsyncSession, now: list[datetime]) -> None:
    world, number, item = await world_with_parcel(db_session)
    made = await ask(db_session, world, number, item)
    service = build_return_requests(db_session)
    assert (await service.seller_list(world.other, None, None, 20)).items == []
    with pytest.raises(ReturnNotFound):
        await service.seller_get(world.other, made.number)
    with pytest.raises(ReturnNotFound):
        await service.seller_decide(world.other, made.number, True)
    with pytest.raises(ReturnNotFound):
        await service.get_mine(world.owner_id, made.number)
    with pytest.raises(PermissionMissing):
        await service.seller_list(staff_context(world.context, products=True), None, None, 20)
    assert (await service.mine(world.buyer.user_id, None, 20)).items[0].shop_name


async def test_the_whole_way_with_exact_money(
    db_session: AsyncSession,
    now: list[datetime],
    sms_outbox: list[tuple[str, str]],
    task_calls: dict[str, list[tuple[object, ...]]],
) -> None:
    register_event_handlers()
    world, number, item = await world_with_parcel(db_session, qty=3)
    await set_shop(db_session, world.context.seller_id, commission_bps=2000)  # later change
    before = await stock_of(db_session, world.mine.variant_id)
    assert before == (97, 0)
    sale = [("sale", 300_000), ("commission", -30_000)]
    assert await entries(db_session, world.context.seller_id) == sale

    made = await ask(db_session, world, number, item, qty=2, refund_method="nagad")
    service = build_return_requests(db_session)
    await back_date(db_session, made.number, at(1))
    approved = await service.seller_decide(world.context, made.number, True)
    # no courier delivered it: the shop collects it itself
    assert approved.status == "approved" and approved.pickup_courier == "manual"
    assert approved.can_receive and task_calls["return_pickup"] == []
    done = await service.seller_receive(world.context, made.number)

    assert done.status == "received" and done.refund_total_poisha == 200_000
    assert done.refund_total_display == "Tk 2,000"
    assert await stock_of(db_session, world.mine.variant_id) == (99, 0)
    assert (
        await one(
            db_session,
            "SELECT change FROM stock_movements WHERE reason = 'order_returned' AND variant_id = :v",
            v=world.mine.variant_id,
        )
        == 2
    )
    # the commission of the order's own rate (10%), not today's
    assert await entries(db_session, world.context.seller_id) == [
        *sale,
        ("refund", -200_000),
        ("commission", 20_000),
    ]
    refunds = build_returns_service(db_session)
    (refund,) = (await refunds.page(None, None, 20)).items
    assert (refund.amount_poisha, refund.status, refund.method) == (200_000, "pending", "nagad")
    admin = await staff(db_session)
    with pytest.raises(RefundOfReturn):
        await refunds.cancel(refund.id, "Mistake", admin)
    await refunds.process(refund.id, "NAGAD-1", admin)
    # paying it does not charge the shop again
    assert len(await entries(db_session, world.context.seller_id)) == 4
    assert (await service.get_mine(world.buyer.user_id, made.number)).status == "refunded"
    with pytest.raises(WrongReturnState):
        await service.seller_receive(world.context, made.number)
    assert task_calls["return_text"]

    # the last unit: what is left of the line, to the poisha
    rest = await ask(db_session, world, number, item, qty=1)
    await back_date(db_session, rest.number, at(1))
    await service.seller_decide(world.context, rest.number, True)
    assert (await service.seller_receive(world.context, rest.number)).refund_total_poisha == (
        100_000
    )
    assert (await entries(db_session, world.context.seller_id))[-2:] == [
        ("refund", -100_000),
        ("commission", 10_000),
    ]
    assert await stock_of(db_session, world.mine.variant_id) == (100, 0)


async def test_a_replacement_moves_no_money(db_session: AsyncSession, now: list[datetime]) -> None:
    world, number, item = await world_with_parcel(db_session)
    made = await ask(db_session, world, number, item, resolution="replacement")
    service = build_return_requests(db_session)
    await back_date(db_session, made.number, at(1))
    await service.seller_decide(world.context, made.number, True)
    done = await service.seller_receive(world.context, made.number)
    assert done.status == "closed" and done.refund_total_poisha == 0
    assert len(await entries(db_session, world.context.seller_id)) == 2


async def test_an_item_already_refunded_is_not_refunded_twice(
    db_session: AsyncSession, now: list[datetime]
) -> None:
    from app.modules.returns.schemas import RefundIn

    world, number, item = await world_with_parcel(db_session)
    made = await ask(db_session, world, number, item)
    service = build_return_requests(db_session)
    await back_date(db_session, made.number, at(1))
    await service.seller_decide(world.context, made.number, True)
    # an admin refunds the whole line by hand meanwhile
    await build_returns_service(db_session).create(
        RefundIn(
            seller_order_number=number,
            order_item_id=item,
            qty=1,
            amount_poisha=100_000,
            method="cash",
            reason="Paid at the door",
            item_returned=True,
        ),
        await staff(db_session),
        uuid.uuid4().hex,
    )
    done = await service.seller_receive(world.context, made.number)
    assert done.status == "closed" and done.refund_total_poisha == 0


async def test_a_courier_fetches_it(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    task_calls: dict[str, list[tuple[object, ...]]],
) -> None:
    from app.workers.tasks import returns as tasks
    from tests.factories.checkout import advance
    from tests.factories.seller import booked

    @asynccontextmanager
    async def in_this_test() -> AsyncIterator[AsyncSession]:
        yield db_session  # never the real database: the task runs inside the rolled-back test
        await db_session.flush()

    monkeypatch.setattr(tasks, "task_session", in_this_test)
    register_event_handlers()
    world = await make_world(db_session)
    number = await booked(db_session, world, "pathao")
    await advance(db_session, number, "handed_to_courier", "out_for_delivery", "delivered")
    item = await one(
        db_session,
        "SELECT i.id FROM order_items i JOIN seller_orders s ON s.id = i.seller_order_id "
        "WHERE s.number = :n",
        n=number,
    )
    made = await ask(db_session, world, number, item)
    service = build_return_requests(db_session)
    approved = await service.seller_decide(world.context, made.number, True)
    assert approved.pickup_courier == "pathao"
    request_id = await one(db_session, "SELECT id FROM return_requests")
    assert (str(request_id),) in task_calls["return_pickup"]
    FakeCourier.fail_with = "Pickup area not covered"
    assert await tasks.run_pickup(str(request_id)) == "failed"
    FakeCourier.fail_with = None
    failed = await service.seller_get(world.context, made.number)
    assert failed.pickup_error and failed.can_book_pickup and failed.status == "approved"
    await service.seller_book_pickup(world.context, made.number)
    with pytest.raises(WrongReturnState):
        await service.seller_book_pickup(world.context, made.number)
    assert await tasks.run_pickup(str(request_id)) == "booked"
    assert await tasks.run_pickup(str(request_id)) == "skipped"
    after = await service.get_mine(world.buyer.user_id, made.number)
    assert after.status == "pickup_booked" and after.pickup_tracking_code
    courier, shipment = FakeCourier.booked[-1]
    # from the customer to the shop, nothing to collect
    assert courier == "pathao" and shipment.reference == made.number
    assert shipment.cod_amount_poisha == 0 and shipment.destination.area == "Mirpur"
    assert await tasks.run_text(str(request_id)) is True
    assert await tasks.run_text(str(uuid.uuid4())) is False
