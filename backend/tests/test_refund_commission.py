"""A refund gives the shop back the commission on the money returned (exact poisha)."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ledger.dependencies import build_ledger_service
from app.modules.returns.dependencies import build_returns_service
from app.modules.returns.schemas import RefundIn
from tests.factories.money import delivered, entries, parcel_id, priced, staff
from tests.factories.seller import ShopWorld, make_world, one, set_shop


async def sold(
    session: AsyncSession, price: int, bps: int | None = None, qty: int = 1
) -> tuple[ShopWorld, str]:
    world = await make_world(session)
    await priced(session, world, price)
    if bps is not None:
        await set_shop(session, world.context.seller_id, commission_bps=bps)
    return world, await delivered(session, world, qty=qty)


async def pay_refund(session: AsyncSession, number: str, amount: int, qty: int = 1) -> None:
    returns = build_returns_service(session)
    admin = await staff(session)
    item = await one(
        session,
        "SELECT i.id FROM order_items i JOIN seller_orders o ON o.id = i.seller_order_id "
        "WHERE o.number = :n",
        n=number,
    )
    refund = await returns.create(
        RefundIn(
            seller_order_number=number,
            order_item_id=item,
            qty=qty,
            amount_poisha=amount,
            method="cash",
            reason="Came back",
            item_returned=True,
        ),
        admin,
        uuid.uuid4().hex,
    )
    await returns.process(refund.id, "CASH-1", admin)


async def test_tk_1000_refunded_in_full_returns_tk_100(db_session: AsyncSession) -> None:
    world, number = await sold(db_session, 100_000)
    await pay_refund(db_session, number, 100_000)
    assert await entries(db_session, world.context.seller_id) == [
        ("sale", 100_000),
        ("commission", -10_000),
        ("refund", -100_000),
        ("commission", 10_000),
    ]
    balance = await build_ledger_service(db_session).balance(world.context.seller_id)
    assert balance.total_poisha == 0


@pytest.mark.usefixtures("plans_on")
@pytest.mark.parametrize(
    ("price", "bps", "refund", "back"),
    [
        (100_000, 1000, 40_000, 4_000),  # a part: Tk 400 returns Tk 40
        (100_000, 750, 12_345, 926),  # 925.875 rounds up
        (100_000, 1000, 5, 1),  # exactly half a poisha rounds up
        (100_000, 1000, 4, 0),  # below half: no entry at all
        (100_000, 0, 100_000, 0),  # no commission was charged
    ],
)
async def test_the_share_is_rounded_half_up(
    db_session: AsyncSession, price: int, bps: int, refund: int, back: int
) -> None:
    world, number = await sold(db_session, price, bps)
    await pay_refund(db_session, number, refund)
    after = await entries(db_session, world.context.seller_id)
    tail = after[after.index(("refund", -refund)) + 1 :]
    assert tail == ([("commission", back)] if back else [])


@pytest.mark.usefixtures("plans_on")
async def test_the_rate_of_the_order_counts_not_the_shop_rate_today(
    db_session: AsyncSession,
) -> None:
    world, number = await sold(db_session, 100_000, 1000)
    await set_shop(db_session, world.context.seller_id, commission_bps=300)
    await pay_refund(db_session, number, 100_000)
    assert (await entries(db_session, world.context.seller_id))[-1] == ("commission", 10_000)


@pytest.mark.usefixtures("plans_on")
async def test_parts_never_return_more_than_was_charged(db_session: AsyncSession) -> None:
    # 3 x 111 at 15 percent: charged 50; each third alone rounds to 17, which would be 51
    world, number = await sold(db_session, 111, 1500, qty=3)
    for _ in range(3):
        await pay_refund(db_session, number, 111)
    returned = [
        a for t, a in await entries(db_session, world.context.seller_id) if t == "commission"
    ]
    assert returned == [-50, 17, 17, 16]


async def test_the_same_refund_is_booked_once(db_session: AsyncSession) -> None:
    world, number = await sold(db_session, 100_000)
    ledger = build_ledger_service(db_session)
    admin = await staff(db_session)
    parcel = await parcel_id(db_session, number)
    refund = uuid.uuid4()
    for _ in range(2):
        await ledger.record_refund(
            world.context.seller_id, parcel, refund, 50_000, "Half", admin.user_id
        )
    assert (await entries(db_session, world.context.seller_id))[2:] == [
        ("refund", -50_000),
        ("commission", 5_000),
    ]
