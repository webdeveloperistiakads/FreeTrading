"""The money rules, with exact numbers (all amounts are poisha: Tk 1 = 100).

Phase: 6
"""

import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import events
from app.core.config import get_settings
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.ledger.exceptions import InvalidPayoutMove, PayoutNotFound, ZeroAdjustment
from app.modules.ledger.schemas import AdjustmentIn
from app.modules.sellers.dependencies import build_plans_service
from app.modules.sellers.events import register_event_handlers as seller_events
from app.modules.sellers.exceptions import (
    AlreadyOnPlan,
    OwnerOnly,
    PermissionMissing,
    PlanLimitReached,
    PlanNameTaken,
    PlanNotFound,
    ShopNotActive,
)
from app.modules.sellers.schemas import PlanIn
from app.modules.shipping.dependencies import build_shipments_service
from tests.factories.checkout import advance
from tests.factories.money import (
    TO_DOOR,
    delivered,
    entries,
    parcel_id,
    placed,
    priced,
    staff,
    verified_account,
)
from tests.factories.seller import ShopWorld, make_world, one, set_shop, staff_context

DAY = date(2027, 1, 3)


async def world_at(session: AsyncSession, price: int = 100_000) -> ShopWorld:
    world = await make_world(session)
    await priced(session, world, price)
    return world


@pytest.fixture
def no_window(monkeypatch: pytest.MonkeyPatch) -> None:
    """Delivered money is available at once."""
    monkeypatch.setattr(get_settings(), "RETURN_WINDOW_DAYS", 0)


# ---------------------------------------------------------------------- delivery
async def test_tk_1000_at_ten_percent(db_session: AsyncSession) -> None:
    world = await world_at(db_session)
    await delivered(db_session, world)
    assert await entries(db_session, world.context.seller_id) == [
        ("sale", 100_000),
        ("commission", -10_000),
    ]
    after = await one(
        db_session,
        "SELECT count(*) FROM seller_ledger_entries e JOIN seller_orders o ON "
        "o.id = e.seller_order_id WHERE e.available_at = o.cash_collected_at + interval '7 days'",
    )
    assert after == 2
    balance = await build_ledger_service(db_session).balance(world.context.seller_id)
    assert (balance.total_poisha, balance.available_poisha, balance.pending_poisha) == (
        90_000,
        0,
        90_000,
    )
    assert balance.total_display == "Tk 900"
    # the shop of the other parcel got nothing
    assert await entries(db_session, world.other.seller_id) == []


async def test_entries_are_written_once(db_session: AsyncSession) -> None:
    world = await world_at(db_session)
    number = await delivered(db_session, world)
    ledger = build_ledger_service(db_session)
    assert await ledger.record_delivery(await parcel_id(db_session, number)) is False
    assert await ledger.reconcile() == 0
    assert len(await entries(db_session, world.context.seller_id)) == 2


async def test_nothing_before_delivery_and_a_lost_task_is_caught_up(
    db_session: AsyncSession,
) -> None:
    world = await world_at(db_session)
    number = await placed(db_session, world)
    ledger = build_ledger_service(db_session)
    parcel = await parcel_id(db_session, number)
    assert await ledger.record_delivery(parcel) is False
    assert await ledger.record_delivery(uuid.uuid4()) is False
    await advance(db_session, number, *TO_DOOR)
    assert await entries(db_session, world.context.seller_id) == []  # the task never ran
    assert await ledger.reconcile() == 1
    assert len(await entries(db_session, world.context.seller_id)) == 2


async def test_delivery_publishes_for_each_parcel(
    db_session: AsyncSession, task_calls: dict[str, list[tuple[object, ...]]]
) -> None:
    from app.modules.ledger.events import register_event_handlers

    register_event_handlers()
    world = await world_at(db_session)
    number = await placed(db_session, world)
    await advance(db_session, number, *TO_DOOR)
    assert task_calls["ledger"] == [(str(await parcel_id(db_session, number)),)]


@pytest.mark.usefixtures("plans_on")
@pytest.mark.parametrize(
    ("price", "bps", "commission"),
    [(100_000, 1000, 10_000), (12_345, 750, 926), (333, 1500, 50), (100_000, 0, 0)],
)
async def test_commission_is_rounded_half_up(
    db_session: AsyncSession, price: int, bps: int, commission: int
) -> None:
    world = await world_at(db_session, price)
    await set_shop(db_session, world.context.seller_id, commission_bps=bps)
    await delivered(db_session, world)
    wrote = await entries(db_session, world.context.seller_id)
    expected = [("sale", price)] + ([("commission", -commission)] if commission else [])
    assert wrote == expected


async def test_courier_charge_when_freya_booked_it(db_session: AsyncSession) -> None:
    world = await world_at(db_session)
    number = await placed(db_session, world)
    await advance(db_session, number, "confirmed", "packed")
    shipments = build_shipments_service(db_session)
    await shipments.book(world.context, number, "pathao")
    shipment = await one(db_session, "SELECT id FROM shipments")
    request = await shipments.claim_booking(shipment)
    assert request is not None
    from app.integrations.couriers import get_courier

    await shipments.record_booking(shipment, await get_courier("pathao").book(request))
    await advance(db_session, number, "handed_to_courier", "out_for_delivery", "delivered")
    await build_ledger_service(db_session).record_delivery(await parcel_id(db_session, number))
    assert await entries(db_session, world.context.seller_id) == [
        ("sale", 100_000),
        ("commission", -10_000),
        ("delivery_fee", -6_000),
    ]


async def test_own_delivery_keeps_the_cash_so_only_commission_is_owed(
    db_session: AsyncSession,
) -> None:
    world = await world_at(db_session)
    number = await placed(db_session, world)
    await advance(db_session, number, "confirmed", "packed")
    await build_shipments_service(db_session).book(world.context, number, "manual")
    await advance(db_session, number, "handed_to_courier", "out_for_delivery", "delivered")
    await build_ledger_service(db_session).record_delivery(await parcel_id(db_session, number))
    assert await entries(db_session, world.context.seller_id) == [
        ("sale", 100_000),
        ("commission", -10_000),
        ("adjustment", -100_000),
    ]


@pytest.mark.usefixtures("plans_on")
async def test_commission_comes_from_shop_then_plan_then_setting(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = await world_at(db_session)
    seller = world.context.seller_id
    admin = await staff(db_session)
    plans = build_plans_service(db_session)
    growth = await plans.save_plan(
        PlanIn(name="Growth", monthly_fee_poisha=0, commission_bps=500), admin
    )
    monkeypatch.setattr(get_settings(), "COMMISSION_RATE_BPS", 900)

    async def charged() -> int:
        number = await placed(db_session, world)
        return await one(
            db_session, "SELECT commission_poisha FROM seller_orders WHERE number = :n", n=number
        )

    assert await charged() == 9_000  # the setting
    await build_ledger_service(db_session).subscribe(world.context, growth.id)
    assert await charged() == 5_000  # the plan
    await set_shop(db_session, seller, commission_bps=200)
    assert await charged() == 2_000  # the shop's own rate wins
    assert (await plans.my_plans(world.context)).commission_bps == 200


async def test_entries_can_never_be_changed_or_removed(db_session: AsyncSession) -> None:
    world = await world_at(db_session)
    await delivered(db_session, world)
    for statement in (
        "UPDATE seller_ledger_entries SET amount_poisha = 1",
        "DELETE FROM seller_ledger_entries",
    ):
        with pytest.raises(DBAPIError, match="never changed or removed"):
            async with db_session.begin_nested():
                await db_session.execute(text(statement))
    assert len(await entries(db_session, world.context.seller_id)) == 2


async def test_listing_has_a_running_balance(db_session: AsyncSession) -> None:
    world = await world_at(db_session)
    number = await delivered(db_session, world)
    ledger = build_ledger_service(db_session)
    page = await ledger.seller_entries(
        world.context, kind=None, since=None, until=None, cursor=None, limit=1
    )
    newest = page.items[0]
    assert (newest.type, newest.balance_after_poisha, newest.order_number) == (
        "commission",
        90_000,
        number,
    )
    assert not newest.is_available and page.next_cursor
    older = await ledger.entries(world.context.seller_id, cursor=page.next_cursor, limit=5)
    assert [(e.type, e.balance_after_poisha) for e in older.items] == [("sale", 100_000)]
    assert older.next_cursor is None
    # a filtered list still counts the balance over everything
    only = await ledger.entries(world.context.seller_id, kind="commission")
    assert [e.balance_after_poisha for e in only.items] == [90_000]
    today = date.today()
    assert (await ledger.entries(world.context.seller_id, since=today, until=today)).items
    tomorrow = today + timedelta(days=2)
    assert not (await ledger.entries(world.context.seller_id, since=tomorrow)).items
    for denied in (
        ledger.seller_balance(staff_context(world.context, orders=True)),
        ledger.seller_payouts(staff_context(world.context, orders=True), None, 5),
    ):
        with pytest.raises(PermissionMissing):
            await denied
    assert (await ledger.seller_balance(world.context)).total_poisha == 90_000


async def test_adjustments_need_an_amount_and_are_audited(db_session: AsyncSession) -> None:
    world = await world_at(db_session)
    ledger = build_ledger_service(db_session)
    admin = await staff(db_session)
    seller = world.context.seller_id
    with pytest.raises(ZeroAdjustment):
        await ledger.adjust(
            seller, AdjustmentIn(amount_poisha=0, note="nothing"), admin, "key-zero-1"
        )
    data = AdjustmentIn(amount_poisha=-2_500, note="Packaging charge")
    first = await ledger.adjust(seller, data, admin, "key-adjust-1")
    again = await ledger.adjust(seller, data, admin, "key-adjust-1")
    assert first.total_poisha == again.total_poisha == -2_500
    assert await entries(db_session, seller) == [("adjustment", -2_500)]
    audit = await one(
        db_session, "SELECT after->>'total_poisha' FROM audit_logs WHERE action='ledger.adjust'"
    )
    assert audit == "-2500"


# ---------------------------------------------------------------------- payouts
async def test_payout_needs_the_minimum_a_checked_account_and_an_open_shop(
    db_session: AsyncSession, no_window: None
) -> None:
    world = await world_at(db_session, 50_000)  # Tk 500 - Tk 50 = Tk 450, below Tk 500
    ledger = build_ledger_service(db_session)
    await delivered(db_session, world)
    assert (await ledger.run_payouts(run_date=DAY)).created == 0  # no account
    await verified_account(db_session, world)
    assert (await ledger.run_payouts(run_date=DAY)).created == 0  # below the minimum
    await delivered(db_session, world)
    await set_shop(db_session, world.context.seller_id, status="suspended")
    assert (await ledger.run_payouts(run_date=DAY)).created == 0
    await set_shop(db_session, world.context.seller_id, status="active")
    assert (await ledger.run_payouts(run_date=DAY)).total_poisha == 90_000


async def test_money_inside_the_return_window_waits(db_session: AsyncSession) -> None:
    world = await world_at(db_session)
    await verified_account(db_session, world)
    await delivered(db_session, world)
    assert (await build_ledger_service(db_session).run_payouts(run_date=DAY)).created == 0


async def test_the_job_pays_once_even_when_run_twice(
    db_session: AsyncSession, no_window: None
) -> None:
    world = await world_at(db_session)
    await verified_account(db_session, world)
    await delivered(db_session, world)
    ledger = build_ledger_service(db_session)
    first = await ledger.run_payouts(run_date=DAY)
    assert (first.created, first.total_poisha) == (1, 90_000)
    second = await ledger.run_payouts(run_date=DAY)
    assert (second.created, second.total_poisha, second.payout_ids) == (0, 0, [])
    assert await entries(db_session, world.context.seller_id) == [
        ("sale", 100_000),
        ("commission", -10_000),
        ("payout", -90_000),
    ]
    assert (await ledger.balance(world.context.seller_id)).total_poisha == 0
    assert await one(db_session, "SELECT count(*) FROM payouts") == 1
    # more money later the same day still waits for the next run
    await delivered(db_session, world)
    assert (await ledger.run_payouts(run_date=DAY)).created == 0
    assert (await ledger.run_payouts(run_date=DAY + timedelta(days=7))).created == 1


async def test_a_refund_after_payout_goes_negative_and_the_next_payout_waits(
    db_session: AsyncSession, no_window: None
) -> None:
    world = await world_at(db_session)
    seller = world.context.seller_id
    admin = await staff(db_session)
    await verified_account(db_session, world)
    number = await delivered(db_session, world)
    ledger = build_ledger_service(db_session)
    assert (await ledger.run_payouts(run_date=DAY)).total_poisha == 90_000
    await ledger.record_refund(
        seller,
        await parcel_id(db_session, number),
        uuid.uuid4(),
        100_000,
        "Broken",
        admin.user_id,
    )
    balance = await ledger.balance(seller)
    assert (balance.total_poisha, balance.available_poisha) == (-90_000, -90_000)
    assert balance.available_display == "-Tk 900"
    await delivered(db_session, world)  # +90,000: back to zero
    assert (await ledger.run_payouts(run_date=DAY + timedelta(days=7))).created == 0
    await delivered(db_session, world)  # +90,000: payable again
    third = await ledger.run_payouts(run_date=DAY + timedelta(days=14))
    assert third.total_poisha == 90_000


async def test_money_still_in_the_window_that_is_negative_lowers_the_payout(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = await world_at(db_session)
    seller = world.context.seller_id
    ledger = build_ledger_service(db_session)
    await verified_account(db_session, world)
    await ledger.adjust(
        seller,
        AdjustmentIn(amount_poisha=100_000, note="Opening"),
        await staff(db_session),
        "key-open-1",
    )
    await db_session.execute(
        text(
            "INSERT INTO seller_ledger_entries (id, seller_id, type, amount_poisha, available_at) "
            "VALUES (gen_random_uuid(), :s, 'adjustment', -30000, now() + interval '3 days')"
        ),
        {"s": seller},
    )
    assert (await ledger.run_payouts(run_date=DAY)).total_poisha == 70_000


async def test_paying_by_hand(
    db_session: AsyncSession, no_window: None, sms_outbox: list[tuple[str, str]]
) -> None:
    seller_events()
    world = await world_at(db_session)
    seller = world.context.seller_id
    admin = await staff(db_session)
    await verified_account(db_session, world)
    await delivered(db_session, world)
    ledger = build_ledger_service(db_session)
    (payout_id,) = (await ledger.run_payouts(admin, run_date=DAY)).payout_ids
    shown = await ledger.get_payout(payout_id)
    assert shown.account_number == "+8801712345678" and shown.status == "pending"
    own = (await ledger.seller_payouts(world.context, None, 5)).items[0]
    assert own.account_number == "••••5678" and own.amount_poisha == 90_000

    assert (await ledger.mark_processing(payout_id, admin)).status == "processing"
    with pytest.raises(InvalidPayoutMove):
        await ledger.mark_processing(payout_id, admin)
    sms_outbox.clear()
    pending = events.start_collecting()
    paid = await ledger.mark_paid(payout_id, "TX-99812", admin)
    await events.flush(pending)
    assert paid.status == "paid" and paid.reference == "TX-99812" and paid.paid_at
    ((_, message),) = sms_outbox
    assert "Tk 900" in message and "TX-99812" in message and "5678" in message
    for change in (
        ledger.mark_failed(payout_id, "too late", admin),
        ledger.mark_paid(payout_id, "again", admin),
    ):
        with pytest.raises(InvalidPayoutMove):
            await change
    with pytest.raises(PayoutNotFound):
        await ledger.get_payout(uuid.uuid4())
    assert (await ledger.balance(seller)).total_poisha == 0


async def test_a_failed_payout_returns_the_money_and_can_be_made_again(
    db_session: AsyncSession, no_window: None
) -> None:
    world = await world_at(db_session)
    seller = world.context.seller_id
    admin = await staff(db_session)
    await verified_account(db_session, world)
    await delivered(db_session, world)
    ledger = build_ledger_service(db_session)
    (payout_id,) = (await ledger.run_payouts(run_date=DAY)).payout_ids
    failed = await ledger.mark_failed(payout_id, "Wrong number", admin)
    assert failed.status == "failed" and failed.failure_reason == "Wrong number"
    assert (await entries(db_session, seller))[-1] == ("adjustment", 90_000)
    assert (await ledger.balance(seller)).total_poisha == 90_000
    with pytest.raises(InvalidPayoutMove):
        await ledger.mark_failed(payout_id, "again", admin)
    assert (await ledger.run_payouts(run_date=DAY)).total_poisha == 90_000
    listed = await ledger.list_payouts(None, seller, None, 1)
    rest = await ledger.list_payouts(None, None, listed.next_cursor, 5)
    assert {listed.items[0].status, rest.items[0].status} == {"pending", "failed"}
    assert [p.status for p in (await ledger.list_payouts("failed", None, None, 5)).items] == [
        "failed"
    ]


# ---------------------------------------------------------------------- plans
@pytest.mark.usefixtures("plans_on")
async def test_plan_fee_is_charged_once_a_month(db_session: AsyncSession) -> None:
    world = await world_at(db_session)
    seller = world.context.seller_id
    admin = await staff(db_session)
    plans = build_plans_service(db_session)
    ledger = build_ledger_service(db_session)
    pro = await plans.save_plan(
        PlanIn(name="Pro", monthly_fee_poisha=399_900, commission_bps=300, product_limit=2), admin
    )
    free = await plans.save_plan(
        PlanIn(name="Starter", monthly_fee_poisha=0, commission_bps=800), admin
    )
    with pytest.raises(PlanNameTaken):
        await plans.save_plan(PlanIn(name="pro", monthly_fee_poisha=1, commission_bps=1), admin)
    with pytest.raises(PlanNotFound):
        await ledger.subscribe(world.context, uuid.uuid4())
    with pytest.raises(OwnerOnly):
        await ledger.subscribe(staff_context(world.context, money=True), pro.id)

    chosen = await ledger.subscribe(world.context, pro.id)
    assert chosen.fee_charged_poisha == 399_900
    assert await entries(db_session, seller) == [("subscription_fee", -399_900)]
    with pytest.raises(AlreadyOnPlan):
        await ledger.subscribe(world.context, pro.id)
    assert await ledger.renew_subscriptions() == 0  # not due
    await db_session.execute(
        text("UPDATE seller_subscriptions SET ends_at = now() - interval '1 hour'")
    )
    assert await ledger.renew_subscriptions() == 1
    assert await ledger.renew_subscriptions() == 0  # run twice: charged once
    assert await entries(db_session, seller) == [("subscription_fee", -399_900)] * 2

    # a withdrawn plan is not renewed or charged
    await plans.retire_plan(pro.id, admin)
    await db_session.execute(
        text("UPDATE seller_subscriptions SET ends_at = now() - interval '1 hour'")
    )
    assert await ledger.renew_subscriptions() == 0
    assert await one(db_session, "SELECT status FROM seller_subscriptions") == "expired"
    with pytest.raises(PlanNotFound):
        await ledger.subscribe(world.context, pro.id)
    await ledger.subscribe(world.context, free.id)
    assert len(await entries(db_session, seller)) == 2  # free: nothing charged
    assert [p.name for p in await plans.public_plans()] == ["Starter"]
    assert len(await plans.all_plans()) == 2
    with pytest.raises(PlanNotFound):
        await plans.retire_plan(uuid.uuid4(), admin)
    with pytest.raises(PlanNotFound):
        await plans.save_plan(
            PlanIn(name="X1", monthly_fee_poisha=0, commission_bps=0), admin, uuid.uuid4()
        )
    await set_shop(db_session, seller, status="suspended")
    with pytest.raises(ShopNotActive):
        await ledger.subscribe(world.context, free.id)


@pytest.mark.usefixtures("plans_on")
async def test_the_plan_limits_products(db_session: AsyncSession) -> None:
    from app.modules.catalog.dependencies import get_seller_catalog
    from app.modules.catalog.seller_schemas import SellerProductIn, SellerVariantIn
    from tests.factories import create_category

    world = await world_at(db_session)
    admin = await staff(db_session)
    one_only = await build_plans_service(db_session).save_plan(
        PlanIn(name="Tiny", monthly_fee_poisha=0, commission_bps=800, product_limit=1), admin
    )
    await build_ledger_service(db_session).subscribe(world.context, one_only.id)
    category = await create_category(db_session, "toys")
    with pytest.raises(PlanLimitReached):  # the shop already has one product
        await get_seller_catalog(db_session).create_product(
            world.context,
            SellerProductIn(
                name="One too many",
                category_id=category,
                variants=[SellerVariantIn(price_poisha=100)],
            ),
        )


# ---------------------------------------------------------------------- the jobs
async def test_money_tasks(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch, no_window: None
) -> None:
    from collections.abc import AsyncIterator
    from contextlib import asynccontextmanager

    from app.workers.tasks import payouts as tasks

    @asynccontextmanager
    async def session() -> AsyncIterator[AsyncSession]:
        yield db_session
        await db_session.flush()

    monkeypatch.setattr(tasks, "task_session", session)
    world = await world_at(db_session)
    await verified_account(db_session, world)
    number = await placed(db_session, world)
    await advance(db_session, number, *TO_DOOR)
    assert await tasks.run_record_delivery(str(await parcel_id(db_session, number))) is True
    assert await tasks.run_weekly_payouts() == 1
    assert await tasks.run_weekly_payouts() == 0
    assert await tasks.run_daily_money() == {"entries": 0, "renewed": 0}


def test_weekly_schedule_and_settings() -> None:
    from pydantic import ValidationError

    from app.core.config import Settings
    from app.workers.schedules import beat_schedule

    weekly = beat_schedule["weekly-payouts"]["schedule"]
    assert weekly.day_of_week == {0} and weekly.hour == {10} and weekly.minute == {0}
    assert get_settings().TIMEZONE == "Asia/Dhaka"
    with pytest.raises(ValidationError):
        Settings(PAYOUT_WEEKDAY="someday")
    with pytest.raises(ValidationError):
        Settings(COMMISSION_RATE_BPS=20_000)
