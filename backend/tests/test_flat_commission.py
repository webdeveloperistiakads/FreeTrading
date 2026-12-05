"""One flat commission while plans are off; shop and plan rates only with PLANS_ENABLED.

Phase: 9
"""

import json
import re
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.commission import commission_back, commission_rate, order_commission
from app.core.company import fill
from app.core.config import get_settings
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.sellers.dependencies import build_plans_service, build_sellers_service
from app.modules.sellers.exceptions import PlansOff
from app.modules.sellers.schemas import PlanIn
from conftest import LoggedIn
from scripts import seed
from tests.factories import create_shop_member
from tests.factories.checkout import advance, idempotency
from tests.factories.money import TO_DOOR, entries, parcel_id, placed, priced, staff
from tests.factories.seller import ShopWorld, make_world, one, set_shop
from tests.test_refund_commission import pay_refund

A = "/api/v1/admin"
PRICE = 100_000


def plans(monkeypatch: pytest.MonkeyPatch, on: bool) -> None:
    monkeypatch.setattr(get_settings(), "PLANS_ENABLED", on)


async def old_rates(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, fee: int = 0
) -> tuple[ShopWorld, uuid.UUID]:
    """A shop with its own 8 percent rate on a 3 percent plan, both set while plans were on."""
    world = await make_world(session)
    await priced(session, world, PRICE)
    plans(monkeypatch, True)
    plan = await build_plans_service(session).save_plan(
        PlanIn(name="Pro", monthly_fee_poisha=fee, commission_bps=300, product_limit=1),
        await staff(session),
    )
    await build_ledger_service(session).subscribe(world.context, plan.id)
    await set_shop(session, world.context.seller_id, commission_bps=800)
    plans(monkeypatch, False)
    return world, plan.id


async def charged(session: AsyncSession, world: ShopWorld) -> tuple[int, int]:
    number = await placed(session, world)
    where = " FROM seller_orders WHERE number = :n"
    return (
        await one(session, "SELECT commission_poisha" + where, n=number),
        await one(session, "SELECT commission_bps" + where, n=number),
    )


async def booked_and_delivered(session: AsyncSession, number: str) -> None:
    await advance(session, number, *TO_DOOR)
    await build_ledger_service(session).record_delivery(await parcel_id(session, number))


async def balanced(session: AsyncSession, world: ShopWorld) -> int:
    """The balance is exactly the sum of the entries."""
    balance = await build_ledger_service(session).balance(world.context.seller_id)
    assert balance.total_poisha == sum(
        a for _, a in await entries(session, world.context.seller_id)
    )
    return balance.total_poisha


def test_the_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    plans(monkeypatch, False)
    assert commission_rate(800, 300) == commission_rate() == 1000
    assert order_commission(65_005, 800, 300) == (6501, 1000)  # half a poisha rounds up
    monkeypatch.setattr(get_settings(), "COMMISSION_RATE_BPS", 900)
    assert commission_rate(800, 300) == 900
    plans(monkeypatch, True)
    assert (commission_rate(800, 300), commission_rate(None, 300), commission_rate()) == (
        800,
        300,
        900,
    )
    assert commission_rate(0, 300) == 0  # a shop's own 0 percent is a rate, not "empty"


@pytest.mark.parametrize(
    ("refund", "goods", "booked", "back"),
    [
        (100_000, 100_000, 8_000, 8_000),  # in full: exactly what was booked
        (33_333, 100_000, 8_000, 2_667),
        (5, 100_000, 10_000, 1),  # exactly half rounds up
        (4, 100_000, 10_000, 0),
        (500, 0, 0, 0),
    ],
)
def test_the_share_given_back(refund: int, goods: int, booked: int, back: int) -> None:
    assert commission_back(refund, goods, booked) == back


async def test_a_new_order_pays_the_flat_rate_whatever_is_stored(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    world, _ = await old_rates(db_session, monkeypatch)
    seller = world.context.seller_id
    assert await charged(db_session, world) == (10_000, 1000)
    mine = await build_plans_service(db_session).my_plans(world.context)
    assert (mine.commission_bps, mine.plans, mine.current_plan_id) == (1000, [], None)
    assert await build_plans_service(db_session).public_plans() == []
    sellers = build_sellers_service(db_session)
    assert (await sellers.contacts([seller]))[seller].commission_bps == 1000
    assert await sellers.product_limit(seller) is None
    # nothing that was stored is lost
    assert (
        await one(db_session, "SELECT commission_bps FROM sellers WHERE id = :s", s=seller) == 800
    )
    assert await one(db_session, "SELECT plan_id FROM sellers WHERE id = :s", s=seller) is not None


async def test_with_plans_on_the_old_rule_applies(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    world, _ = await old_rates(db_session, monkeypatch)
    plans(monkeypatch, True)
    assert await charged(db_session, world) == (8_000, 800)  # the shop's own rate
    assert await build_sellers_service(db_session).product_limit(world.context.seller_id) == 1
    await set_shop(db_session, world.context.seller_id, commission_bps=None)
    assert await charged(db_session, world) == (3_000, 300)  # then its plan's


async def test_a_refund_of_an_old_order_gives_back_what_was_booked(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    world, _ = await old_rates(db_session, monkeypatch)
    plans(monkeypatch, True)
    number = await placed(db_session, world)
    await booked_and_delivered(db_session, number)
    plans(monkeypatch, False)
    before = await entries(db_session, world.context.seller_id)
    assert before == [("sale", PRICE), ("commission", -8_000)]

    await pay_refund(db_session, number, PRICE)
    after = await entries(db_session, world.context.seller_id)
    assert after == [*before, ("refund", -PRICE), ("commission", 8_000)]  # 8, not today's 10
    assert await balanced(db_session, world) == 0


async def test_the_booked_amount_counts_not_a_rate_worked_out_again(
    db_session: AsyncSession,
) -> None:
    world = await make_world(db_session)
    await priced(db_session, world, PRICE)
    number = await placed(db_session, world)
    await db_session.execute(
        text("UPDATE seller_orders SET commission_poisha = 7000 WHERE number = :n"), {"n": number}
    )
    db_session.expire_all()
    await booked_and_delivered(db_session, number)
    await pay_refund(db_session, number, PRICE // 2)
    assert (await entries(db_session, world.context.seller_id))[-1] == ("commission", 3_500)
    assert await balanced(db_session, world) == PRICE - 7_000 - PRICE // 2 + 3_500


async def test_no_plan_fee_is_charged_and_nobody_joins_a_plan(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    world, plan_id = await old_rates(db_session, monkeypatch, fee=50_000)
    ledger = build_ledger_service(db_session)
    await db_session.execute(
        text("UPDATE seller_subscriptions SET ends_at = now() - interval '1 hour'")
    )
    assert await ledger.renew_subscriptions() == 0
    assert await entries(db_session, world.context.seller_id) == [("subscription_fee", -50_000)]
    assert await one(db_session, "SELECT status FROM seller_subscriptions") == "active"  # kept
    with pytest.raises(PlansOff):
        await ledger.subscribe(world.context, plan_id)


async def test_admin_routes_that_set_a_rate_or_a_plan_are_off(
    admin_user: LoggedIn, db_session: AsyncSession
) -> None:
    world = await make_world(db_session)
    seller = world.context.seller_id
    before = await one(db_session, "SELECT commission_bps FROM sellers WHERE id = :s", s=seller)
    plan = {"name": "Growth", "monthly_fee_poisha": 0, "commission_bps": 500}
    for method, path, body in (
        ("PUT", f"/sellers/{seller}/commission", {"commission_bps": 500}),
        ("POST", "/plans", plan),
        ("PUT", f"/plans/{uuid.uuid4()}", plan),
        ("DELETE", f"/plans/{uuid.uuid4()}", None),
    ):
        r = await admin_user.client.request(method, A + path, json=body, headers=idempotency())
        assert r.status_code == 409, f"{method} {path}: {r.text}"
        assert r.json()["error"]["code"] == "plans_off"
        assert r.json()["error"]["message"] == (
            "Plans are off: every shop pays the same 10% commission."
        )
    db_session.expire_all()
    assert await one(db_session, "SELECT count(*) FROM seller_plans") == 0
    assert (
        await one(db_session, "SELECT commission_bps FROM sellers WHERE id = :s", s=seller)
        == before
    )
    detail = (await admin_user.client.get(f"{A}/sellers/{seller}")).json()
    assert detail["effective_commission_bps"] == 1000
    assert (await admin_user.client.get(f"{A}/plans")).status_code == 200  # reading stays
    assert (await admin_user.client.get("/api/v1/seller-plans")).json() == []
    info = (await admin_user.client.get("/api/v1/site-info")).json()
    assert (info["commission_rate_bps"], info["plans_enabled"]) == (1000, False)


async def test_a_seller_cannot_join_a_plan_and_sees_ten_percent(
    seller_user: LoggedIn, db_session: AsyncSession
) -> None:
    me = seller_user.user.id
    await create_shop_member(db_session, me, slug="flat-shop")
    await db_session.execute(
        text("UPDATE sellers SET commission_bps = 800 WHERE slug = 'flat-shop'")
    )
    db_session.expire_all()
    http = seller_user.client
    r = await http.post(
        "/api/v1/seller/subscription",
        json={"plan_id": str(uuid.uuid4())},
        headers=idempotency(),
    )
    assert (r.status_code, r.json()["error"]["code"]) == (409, "plans_off"), r.text
    # the number the "Your earnings on this product" card and the shop profile use
    assert (await http.get("/api/v1/seller/shop")).json()["commission_bps"] == 1000
    assert (await http.get("/api/v1/seller/plans")).json()["commission_bps"] == 1000


def test_the_seeded_seller_pages_state_the_flat_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    pages = [
        p
        for p in json.loads(seed.DATA.read_text(encoding="utf-8"))["pages"]
        if p["slug"] in ("sell", "seller/plans", "seller/policy")
    ]
    assert len(pages) == 3
    words = json.dumps(fill(pages), ensure_ascii=False)
    assert "10% commission on each sale" in words
    assert not re.search("COMMISSION_PERCENT|Starter|Growth|৳|every 3 days|plan fee", words, re.I)
    assert set(re.findall(r"(\d+)%", words)) == {"10"}
    monkeypatch.setattr(get_settings(), "COMMISSION_RATE_BPS", 750)
    assert fill("{COMMISSION_PERCENT}% commission") == "7.5% commission"
