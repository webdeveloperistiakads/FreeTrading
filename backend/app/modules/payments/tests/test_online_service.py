"""Online payments: money in, money held, money back, with exact numbers.

The shop factory: product one Tk 650 (commission 10 %), product two Tk 540, delivery Tk 60.
The two products belong to two shops, so one of each is two parcels and Tk 1,250 in all:
parcel A Tk 650 + Tk 30 delivery, parcel B Tk 540 + Tk 30 delivery.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.permissions import Role
from app.integrations.payments import set_payment_provider
from app.integrations.payments.base import PaymentError, ProviderStatus
from app.integrations.payments.fake import FakePaymentProvider
from app.modules.admin.schemas import Staff
from app.modules.checkout.dependencies import get_checkout_service
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.orders.dependencies import build_orders_service
from app.modules.orders.events import register_event_handlers
from app.modules.orders.exceptions import AwaitingPayment, NotCancellable, OrderNotFound
from app.modules.payments.exceptions import (
    PaymentMethodUnavailable,
    PaymentNotPossible,
    PaymentRefundFailed,
    PaymentStartFailed,
    ProblemClosed,
    ProblemNotFound,
    RefundTooMuch,
)
from app.modules.payments.online_dependencies import build_online_payments
from app.modules.payments.online_service import EXPIRED_REASON
from app.modules.returns.dependencies import build_returns_service
from app.modules.returns.exceptions import ReferenceNeeded
from app.modules.returns.schemas import RefundIn
from app.modules.shipping.dependencies import build_shipments_service
from tests.factories import create_user
from tests.factories.checkout import Buyer, advance, fill, make_buyer, order
from tests.factories.payments import (
    decide,
    online_order,
    pay,
    payment_id,
    run_out,
    switch_on,
)

TO_DOOR = ("confirmed", "packed", "handed_to_courier", "out_for_delivery")


@pytest.fixture(autouse=True)
def on(monkeypatch: pytest.MonkeyPatch) -> None:
    switch_on(monkeypatch)


@pytest.fixture(autouse=True)
def own_provider() -> Any:
    yield
    set_payment_provider(None)


class Broken(FakePaymentProvider):
    """The payment company is away."""

    async def create_payment(self, *args: Any, **kwargs: Any) -> Any:
        raise PaymentError("away")

    async def verify(self, provider_payment_id: str) -> ProviderStatus:
        raise PaymentError("away")

    async def refund(self, *args: Any, **kwargs: Any) -> Any:
        raise PaymentError("away")

    async def list_payments(self, since: datetime) -> Any:
        raise PaymentError("away")


async def one(session: AsyncSession, query: str, **values: Any) -> Any:
    return await session.scalar(text(query), values)


async def rows(session: AsyncSession, query: str, **values: Any) -> list[tuple[Any, ...]]:
    return [tuple(r) for r in (await session.execute(text(query), values)).all()]


async def stock(session: AsyncSession, buyer: Buyer) -> tuple[int, int]:
    found = await rows(
        session,
        "SELECT stock, reserved FROM product_variants WHERE id = :id",
        id=buyer.shop.first.variant_id,
    )
    return found[0]


async def staff(session: AsyncSession) -> Staff:
    user = await create_user(session, roles=(Role.ADMIN,))
    return Staff(user_id=user.id, role="admin", ip="127.0.0.1")


async def problems(session: AsyncSession) -> list[tuple[Any, ...]]:
    return await rows(
        session,
        "SELECT kind, actual_poisha, refund_poisha, status FROM payment_problems "
        "ORDER BY created_at, kind",
    )


async def parcel_ids(session: AsyncSession, number: str) -> list[uuid.UUID]:
    found = await rows(
        session,
        "SELECT s.id FROM seller_orders s JOIN orders o ON o.id = s.order_id "
        "WHERE o.number = :n ORDER BY s.number",
        n=number,
    )
    return [r[0] for r in found]


async def ledger(session: AsyncSession, parcel: uuid.UUID) -> list[tuple[str, int]]:
    found = await rows(
        session,
        "SELECT type, amount_poisha FROM seller_ledger_entries WHERE seller_order_id = :id "
        "ORDER BY type, amount_poisha",
        id=parcel,
    )
    return [(str(t), int(a)) for t, a in found]


async def paid_order(session: AsyncSession, buyer: Buyer | None = None) -> tuple[Buyer, str, str]:
    buyer = buyer or await make_buyer(session)
    placed = await online_order(session, buyer)
    pid = payment_id(placed)
    assert await pay(session, pid) == "paid"
    return buyer, placed.order_number, pid


# --------------------------------------------------------------------------- the switch
async def test_off_means_cash_only(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ONLINE_PAYMENTS_ENABLED", False)
    buyer = await make_buyer(db_session)
    with pytest.raises(PaymentMethodUnavailable) as refused:
        await online_order(db_session, buyer)
    assert (refused.value.status_code, refused.value.code) == (404, "payment_method_unavailable")
    assert await one(db_session, "SELECT count(*) FROM orders") == 0
    service = build_online_payments(db_session)
    for call in (
        service.ensure_started(buyer.user_id, "FT-1"),
        service.retry(buyer.user_id, "FT-1"),
        service.check_return(buyer.user_id, "FT-1"),
    ):
        with pytest.raises(PaymentMethodUnavailable):
            await call


async def test_a_method_without_settings_is_not_offered(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in {
        "PAYMENT_PROVIDER": "live",
        "BKASH_BASE_URL": "https://bkash.test",
        "BKASH_USERNAME": "u",
        "BKASH_PASSWORD": "p",
        "BKASH_APP_KEY": "k",
        "BKASH_APP_SECRET": "s",
    }.items():
        monkeypatch.setattr(get_settings(), name, value)
    with pytest.raises(PaymentMethodUnavailable):
        await online_order(db_session, await make_buyer(db_session), "nagad")


# --------------------------------------------------------------------------- placing and paying
async def test_an_unpaid_order_holds_stock_and_stays_away_from_shops(
    db_session: AsyncSession,
    sms_outbox: list[tuple[str, str]],
    task_calls: dict[str, list[tuple[object, ...]]],
) -> None:
    register_event_handlers()
    buyer = await make_buyer(db_session)
    before = datetime.now(UTC)
    placed = await online_order(db_session, buyer)
    assert placed.payment_method == "bkash" and placed.total_poisha == 125_000
    orders = build_orders_service(db_session)
    detail = await orders.get_order(buyer.user_id, placed.order_number)
    assert detail.awaiting_payment and detail.can_pay
    assert detail.status_label == "Waiting for payment"
    assert detail.pay_by is not None
    assert timedelta(minutes=14) < detail.pay_by - before <= timedelta(minutes=15, seconds=5)
    assert detail.payment is not None and (detail.payment.method, detail.payment.status) == (
        "bkash",
        "pending",
    )
    assert [p.can_cancel for p in detail.seller_orders] == [False, False]
    listed = await orders.list_orders(buyer.user_id, None, 10)
    assert listed.items[0].awaiting_payment
    track = await orders.track(placed.order_number, detail.address.phone)
    assert track.status_label == "Waiting for payment"
    assert await stock(db_session, buyer) == (10, 1)
    # no text, no shop message, and the shop cannot see or move it
    assert sms_outbox == []
    assert await one(db_session, "SELECT count(*) FROM notifications") == 0
    number = f"{placed.order_number}-A"
    with pytest.raises(AwaitingPayment):
        await orders.move_status(number, "confirmed", actor_type="system")
    with pytest.raises(NotCancellable):
        await orders.cancel(buyer.user_id, placed.order_number, "one only", number)
    seller = await one(
        db_session, "SELECT seller_id FROM seller_orders WHERE number = :n", n=number
    )
    found = await orders.repo.seller_order_for(seller, number)
    assert found is None
    assert await orders.repo.seller_count(seller, "pending") == 0
    assert await orders.repo.seller_sales(seller, before) == (0, 0)
    data = await orders.invoice_data(
        await one(db_session, "SELECT id FROM orders WHERE number = :n", n=placed.order_number)
    )
    assert (data.status, data.method_label, data.payment_reference) == ("due", "bKash", None)


async def test_paying_confirms_the_order(
    db_session: AsyncSession,
    sms_outbox: list[tuple[str, str]],
    fake_pdf: list[str],
) -> None:
    register_event_handlers()
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer, "nagad")
    pid = payment_id(placed)
    service = build_online_payments(db_session)
    # the browser coming back proves nothing: the provider still says "pending"
    state = await service.check_return(buyer.user_id, placed.order_number)
    assert (state.state, state.last_attempt, state.can_pay) == ("waiting", "pending", True)
    await decide(pid)
    state = await service.check_return(buyer.user_id, placed.order_number)
    assert (state.state, state.method, state.can_pay) == ("paid", "nagad", False)
    orders = build_orders_service(db_session)
    detail = await orders.get_order(buyer.user_id, placed.order_number)
    assert not detail.awaiting_payment and detail.status_label == "Order placed"
    assert detail.payment is not None and detail.payment.status == "paid"
    assert detail.payment.reference is not None and detail.payment.reference.startswith("TRX")
    assert await one(db_session, "SELECT payment_status FROM orders") == "paid"
    assert [m[1] for m in sms_outbox] == [
        f"Freya Trading: order {placed.order_number} placed. Tk 1,250 paid online. "
        f"Track: {get_settings().site_link('/track')}"
    ]
    shop_texts = await rows(db_session, "SELECT payload::text FROM notifications")
    joined = " ".join(t[0] for t in shop_texts)
    assert "Tk 570 paid online" in joined and "Tk 680 paid online" in joined
    assert "cash on delivery" not in joined
    number = f"{placed.order_number}-A"
    seller = await one(
        db_session, "SELECT seller_id FROM seller_orders WHERE number = :n", n=number
    )
    shop = await orders.repo.seller_order_for(seller, number)
    assert shop is not None
    await orders.invoice_link(buyer.user_id, placed.order_number)
    page = fake_pdf[-1]
    assert "Paid online" in page and detail.payment.reference in page
    assert "Collect from customer" not in page
    assert "COD ·" not in page and "rider never asks for money" in page


async def test_a_duplicate_callback_changes_nothing(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    register_event_handlers()
    buyer, number, pid = await paid_order(db_session)
    first = await rows(db_session, "SELECT status, paid_at, provider_ref FROM payments")
    service = build_online_payments(db_session)
    assert await service.confirm(pid) == "paid"
    state = await service.check_return(buyer.user_id, number)
    assert state.state == "paid"
    assert await rows(db_session, "SELECT status, paid_at, provider_ref FROM payments") == first
    assert len(sms_outbox) == 1 and await problems(db_session) == []
    assert await one(db_session, "SELECT count(*) FROM notifications") == 2
    assert await service.confirm("FAKEunknown") == "unknown"
    order_id = await one(db_session, "SELECT id FROM orders")
    paid = ProviderStatus("paid", 125_000, "X")
    assert await service.apply(uuid.uuid4(), order_id, paid) == "unknown"
    row = await one(db_session, "SELECT id FROM payments")
    assert await service.apply(row, order_id, paid) == "paid"


@pytest.mark.parametrize("outcome", ["failed", "cancelled"])
async def test_a_failed_payment_keeps_the_order_until_the_hold_ends(
    db_session: AsyncSession, outcome: str
) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    pid = payment_id(placed)
    assert await pay(db_session, pid, outcome) == outcome  # type: ignore[arg-type]
    service = build_online_payments(db_session)
    state = await service.check_return(buyer.user_id, placed.order_number)
    assert (state.state, state.last_attempt, state.can_pay) == ("waiting", outcome, True)
    assert await stock(db_session, buyer) == (10, 1)
    assert await problems(db_session) == []
    # the hold ends: everything is released
    order_id = await run_out(db_session, placed.order_number)
    assert await service.overdue_order_ids() == [order_id]
    assert await service.expire_order(order_id)
    assert await stock(db_session, buyer) == (10, 0)
    detail = await build_orders_service(db_session).get_order(buyer.user_id, placed.order_number)
    assert detail.status == "cancelled" and not detail.can_pay and not detail.awaiting_payment
    assert detail.seller_orders[0].cancelled_reason == EXPIRED_REASON
    state = await service.check_return(buyer.user_id, placed.order_number)
    assert (state.state, state.can_pay) == ("closed", False)
    with pytest.raises(PaymentNotPossible):
        await service.retry(buyer.user_id, placed.order_number)
    assert not await service.expire_order(order_id)  # a second run does nothing
    assert await one(db_session, "SELECT count(*) FROM notifications") == 0


async def test_pay_again_after_a_failure(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    old = payment_id(placed)
    await pay(db_session, old, "failed")
    service = build_online_payments(db_session)
    again = await service.retry(buyer.user_id, placed.order_number)
    assert again.state == "waiting" and again.redirect_url
    new = again.redirect_url.rsplit("/", 1)[1]
    assert new != old
    assert await pay(db_session, new) == "paid"
    statuses = await rows(db_session, "SELECT status FROM payments ORDER BY created_at")
    assert [s[0] for s in statuses] == ["failed", "paid"]
    # asking once more: already paid, no new attempt
    assert (await service.retry(buyer.user_id, placed.order_number)).state == "paid"
    assert await one(db_session, "SELECT count(*) FROM payments") == 2


async def test_pay_again_finds_a_payment_that_arrived(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    await decide(payment_id(placed))  # paid, the callback was lost
    state = await build_online_payments(db_session).retry(buyer.user_id, placed.order_number)
    assert (state.state, state.redirect_url) == ("paid", None)


async def test_money_twice_is_held(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    old = payment_id(placed)
    service = build_online_payments(db_session)
    again = await service.retry(buyer.user_id, placed.order_number)
    assert again.redirect_url
    assert await pay(db_session, again.redirect_url.rsplit("/", 1)[1]) == "paid"
    assert await pay(db_session, old) == "review"
    assert await problems(db_session) == [("paid_twice", 125_000, 125_000, "open")]


async def test_a_wrong_amount_is_never_accepted(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    assert await pay(db_session, payment_id(placed), amount=124_900) == "review"
    assert await one(db_session, "SELECT payment_status FROM orders") == "unpaid"
    assert await problems(db_session) == [("amount_mismatch", 124_900, 124_900, "open")]
    service = build_online_payments(db_session)
    state = await service.check_return(buyer.user_id, placed.order_number)
    assert (state.state, state.can_pay) == ("review", True)
    # the admin sends the money back; the problem is closed and cannot be used twice
    admin = await staff(db_session)
    listed = (await service.problems("open", None, 10)).items
    assert listed[0].can_refund and listed[0].order_number == placed.order_number
    done = await service.refund_problem(listed[0].id, admin)
    assert done.status == "reviewed" and done.refund_reference and not done.can_refund
    assert await rows(db_session, "SELECT status, refunded_poisha FROM payments") == [
        ("refunded", 124_900)
    ]
    with pytest.raises(ProblemClosed):
        await service.refund_problem(listed[0].id, admin)
    with pytest.raises(ProblemNotFound):
        await service.mark_reviewed(uuid.uuid4(), "nothing", admin)
    assert (
        await one(
            db_session,
            "SELECT count(*) FROM audit_logs WHERE action = :a",
            a="payment_problem.refund",
        )
        == 1
    )


async def test_a_timed_out_payment_and_money_that_comes_late(
    db_session: AsyncSession,
) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    pid = payment_id(placed)
    service = build_online_payments(db_session)
    order_id = await one(db_session, "SELECT id FROM orders")
    assert not await service.expire_order(order_id)  # not due yet
    await run_out(db_session, placed.order_number)
    with pytest.raises(PaymentNotPossible):
        await service.ensure_started(buyer.user_id, placed.order_number)
    assert await service.expire_order(order_id)
    assert await rows(db_session, "SELECT status FROM payments") == [("expired",)]
    assert await stock(db_session, buyer) == (10, 0)
    # the customer paid after all
    assert await pay(db_session, pid) == "review"
    assert await problems(db_session) == [("paid_after_cancel", 125_000, 125_000, "open")]
    assert await one(db_session, "SELECT status FROM orders") == "cancelled"
    admin = await staff(db_session)
    problem = (await service.problems(None, None, 10)).items[0]
    reviewed = await service.mark_reviewed(problem.id, "Refunded by phone", admin)
    assert (reviewed.status, reviewed.note) == ("reviewed", "Refunded by phone")


async def test_the_hold_job_takes_a_payment_whose_callback_was_lost(
    db_session: AsyncSession,
) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    await decide(payment_id(placed))
    order_id = await run_out(db_session, placed.order_number)
    service = build_online_payments(db_session)
    assert not await service.expire_order(order_id)
    assert await one(db_session, "SELECT payment_status FROM orders") == "paid"
    assert await stock(db_session, buyer) == (10, 1)


async def test_an_unreachable_company_delays_the_cancellation_for_a_while(
    db_session: AsyncSession,
) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    pid = payment_id(placed)
    order_id = await run_out(db_session, placed.order_number)
    set_payment_provider(Broken())
    service = build_online_payments(db_session)
    with pytest.raises(PaymentStartFailed):
        await service.confirm(pid)
    assert not await service.expire_order(order_id)
    await run_out(db_session, placed.order_number, minutes=46)
    assert await service.expire_order(order_id)
    assert await stock(db_session, buyer) == (10, 0)


async def test_the_company_is_away_when_the_order_is_placed(db_session: AsyncSession) -> None:
    set_payment_provider(Broken())
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    assert placed.redirect_url is None  # the order is kept
    assert await stock(db_session, buyer) == (10, 1)
    service = build_online_payments(db_session)
    with pytest.raises(PaymentStartFailed):
        await service.retry(buyer.user_id, placed.order_number)
    set_payment_provider(None)
    url = await service.ensure_started(buyer.user_id, placed.order_number)
    assert url == await service.ensure_started(buyer.user_id, placed.order_number)


async def test_placing_the_same_order_twice(db_session: AsyncSession) -> None:
    from app.modules.checkout.schemas import PlaceIn, QuoteIn

    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    checkout = get_checkout_service(db_session)
    quote = await checkout.quote(buyer.user_id, QuoteIn(address_id=buyer.address_id))
    data = PlaceIn(
        address_id=buyer.address_id,
        expected_total_poisha=quote.total_poisha,
        payment_method="bkash",
    )
    first = await checkout.place(buyer.user_id, data, "the-same-key-1")
    second = await checkout.place(buyer.user_id, data, "the-same-key-1")
    assert (first.order_number, first.redirect_url) == (second.order_number, second.redirect_url)
    assert await one(db_session, "SELECT count(*) FROM payments") == 1


async def test_only_the_own_online_order(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    cash = (await order(db_session, buyer)).order_number
    service = build_online_payments(db_session)
    with pytest.raises(PaymentNotPossible):
        await service.check_return(buyer.user_id, cash)
    with pytest.raises(PaymentNotPossible):
        await service.retry(buyer.user_id, cash)
    with pytest.raises(PaymentNotPossible):
        await service.ensure_started(buyer.user_id, cash)
    with pytest.raises(OrderNotFound):
        await service.check_return(uuid.uuid4(), cash)


async def test_cancelling_an_unpaid_order(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    orders = build_orders_service(db_session)
    detail = await orders.cancel(buyer.user_id, placed.order_number, "Changed my mind")
    assert detail.status == "cancelled"
    assert detail.payment is not None and detail.payment.status == "cancelled"
    assert await stock(db_session, buyer) == (10, 0)
    assert await problems(db_session) == []  # no money had moved
    order_id = await one(db_session, "SELECT id FROM orders")
    assert not await orders.cancel_unpaid(order_id, "again")


# --------------------------------------------------------------------------- money
async def test_a_delivered_online_order_pays_the_shop_like_cash(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    register_event_handlers()
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    cash = (await order(db_session, buyer)).order_number
    _, online, _ = await paid_order(db_session, buyer)
    orders = build_orders_service(db_session)
    books = build_ledger_service(db_session)
    result = {}
    for number in (cash, online):
        sms_outbox.clear()
        entries = []
        for letter, parcel in zip("AB", await parcel_ids(db_session, number), strict=True):
            await advance(db_session, f"{number}-{letter}", *TO_DOOR, "delivered")
            assert await books.record_delivery(parcel)
            entries.append(await ledger(db_session, parcel))
        if number == online:
            assert any("give the rider no money" in m[1] for m in sms_outbox)
            assert not any("cash ready" in m[1] for m in sms_outbox)
        result[number] = entries
    # 10 % commission on each shop's goods
    assert (
        result[online]
        == result[cash]
        == [
            [("commission", -6500), ("sale", 65_000)],
            [("commission", -5400), ("sale", 54_000)],
        ]
    )
    detail = await orders.get_order(buyer.user_id, online)
    assert detail.status == "delivered"
    assert detail.payment is not None
    assert (detail.payment.status, detail.payment.amount_poisha) == ("paid", 125_000)
    collected = await rows(
        db_session,
        "SELECT o.payment_method, s.cash_collected_poisha FROM seller_orders s "
        "JOIN orders o ON o.id = s.order_id ORDER BY o.payment_method, s.number",
    )
    assert collected == [("bkash", 0), ("bkash", 0), ("cod", 68_000), ("cod", 57_000)]
    money = await orders.parcel_money((await parcel_ids(db_session, online))[0])
    assert money is not None and money.paid_online and money.delivered_at is not None


async def test_a_shop_that_delivers_a_paid_parcel_itself_gets_the_delivery_fee(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.modules.shipping.schemas import BookingCost

    _, number, _ = await paid_order(db_session)
    await advance(db_session, f"{number}-A", *TO_DOOR, "delivered")
    books = build_ledger_service(db_session)

    async def own_delivery(seller_order_id: uuid.UUID) -> BookingCost:
        return BookingCost(courier="manual", delivery_charge_poisha=0)

    monkeypatch.setattr(books.shipping, "booking_cost", own_delivery)
    parcel = (await parcel_ids(db_session, number))[0]
    assert await books.record_delivery(parcel)
    # goods and commission as always; instead of "you kept the cash", its Tk 30 fee is added
    assert await ledger(db_session, parcel) == [
        ("adjustment", 3000),
        ("commission", -6500),
        ("sale", 65_000),
    ]
    assert build_shipments_service(db_session) is not None


async def test_refunding_a_delivered_online_order(db_session: AsyncSession) -> None:
    _, number, _ = await paid_order(db_session)
    parcel_number = f"{number}-A"
    await advance(db_session, parcel_number, *TO_DOOR, "delivered")
    parcel = (await parcel_ids(db_session, number))[0]
    await build_ledger_service(db_session).record_delivery(parcel)
    item = await one(
        db_session,
        "SELECT id FROM order_items WHERE unit_price_poisha = 65000 AND seller_order_id = :s",
        s=parcel,
    )
    admin = await staff(db_session)
    returns = build_returns_service(db_session)
    made = await returns.create(
        RefundIn(
            seller_order_number=parcel_number,
            order_item_id=item,
            qty=1,
            amount_poisha=65_000,
            method="cash",
            reason="Broken",
            item_returned=True,
        ),
        admin,
        uuid.uuid4().hex,
    )
    # money goes back where it came from, whatever was chosen
    assert (made.method, made.paid_online, made.status) == ("bkash", True, "pending")
    set_payment_provider(Broken())
    with pytest.raises(PaymentRefundFailed):
        await returns.process(made.id, None, admin)
    assert await one(db_session, "SELECT status FROM refunds") == "pending"
    set_payment_provider(None)
    done = await returns.process(made.id, None, admin)
    assert done.status == "processed"
    assert done.reference is not None and done.reference.startswith("FAKEREF-")
    assert await ledger(db_session, parcel) == [
        ("commission", -6500),
        ("commission", 6500),
        ("refund", -65_000),
        ("sale", 65_000),
    ]
    assert await rows(db_session, "SELECT status, refunded_poisha FROM payments") == [
        ("paid", 65_000)
    ]
    service = build_online_payments(db_session)
    assert (await service.reconcile()).new_problems == 0
    # never more than what is left of the payment
    with pytest.raises(RefundTooMuch):
        await service.payments.refund_order(
            await one(db_session, "SELECT id FROM orders"), 60_001, "x"
        )
    with pytest.raises(RefundTooMuch):
        await service.payments.refund_order(uuid.uuid4(), 1, "x")


async def test_a_cash_refund_still_needs_a_reference(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    number = (await order(db_session, buyer)).order_number
    await advance(db_session, f"{number}-A", *TO_DOOR, "delivered")
    parcel = (await parcel_ids(db_session, number))[0]
    item = await one(
        db_session, "SELECT id FROM order_items WHERE seller_order_id = :s LIMIT 1", s=parcel
    )
    admin = await staff(db_session)
    returns = build_returns_service(db_session)
    made = await returns.create(
        RefundIn(
            seller_order_number=f"{number}-A",
            order_item_id=item,
            qty=1,
            amount_poisha=100,
            method="bkash",
            reason="Broken",
            item_returned=True,
        ),
        admin,
        uuid.uuid4().hex,
    )
    assert not made.paid_online
    with pytest.raises(ReferenceNeeded):
        await returns.process(made.id, None, admin)


async def test_cancelling_a_paid_parcel_lists_the_money_to_send_back(
    db_session: AsyncSession,
) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    await pay(db_session, payment_id(placed))
    orders = build_orders_service(db_session)
    number = placed.order_number
    # Tk 650 + Tk 540 + Tk 60; parcel B (Tk 540) is cancelled, its delivery share moves to A
    await orders.cancel(buyer.user_id, number, "Not needed", f"{number}-B")
    assert await problems(db_session) == [("refund_due", None, 54_000, "open")]
    await orders.cancel(buyer.user_id, number, "Nor this")
    found = await problems(db_session)
    assert sorted(p[2] for p in found) == [54_000, 71_000]
    service = build_online_payments(db_session)
    admin = await staff(db_session)
    for problem in (await service.problems("open", None, 10)).items:
        assert problem.can_refund
        await service.refund_problem(problem.id, admin)
    assert await rows(db_session, "SELECT status, refunded_poisha FROM payments") == [
        ("refunded", 125_000)
    ]


async def test_a_paid_parcel_that_comes_back_is_listed(db_session: AsyncSession) -> None:
    _, number, _ = await paid_order(db_session)
    await advance(db_session, f"{number}-A", *TO_DOOR, "delivery_failed", "returned_to_seller")
    assert await problems(db_session) == [("refund_due", None, 68_000, "open")]


# --------------------------------------------------------------------------- reconciliation
async def test_reconciliation_finds_every_difference(db_session: AsyncSession) -> None:
    provider = FakePaymentProvider()
    buyer = await make_buyer(db_session)
    # 1: paid there, never recorded here, order already cancelled
    lost = await online_order(db_session, buyer)
    orders = build_orders_service(db_session)
    await orders.cancel(buyer.user_id, lost.order_number, "Changed my mind")
    await decide(payment_id(lost))
    # 2: recorded here, gone there
    _, _, gone = await paid_order(db_session, buyer)
    await provider_forgets(gone, state="failed")
    # 3: amounts and refunds differ
    _, _, other = await paid_order(db_session, buyer)
    await provider_forgets(other, paid=1, refunds={"outside": 500})
    # 4: a payment we know nothing about
    from app.integrations.payments.base import PaymentOrder

    stray = await provider.create_payment(PaymentOrder("FT-X", "ref", "017"), 700, "http://x")
    await provider.decide(stray.provider_payment_id, "paid")
    service = build_online_payments(db_session)
    result = await service.reconcile()
    assert (result.checked, result.unreachable) == (3, 0)
    kinds = sorted(p[0] for p in await problems(db_session))
    assert kinds == [
        "amount_mismatch",
        "missing_here",
        "missing_there",
        "paid_after_cancel",
        "refund_mismatch",
        "unknown_payment",
    ]
    assert result.new_problems == 5  # paid_after_cancel was written while checking
    again = await service.reconcile()
    assert again.new_problems == 0
    listed = await service.admin_payments(None, None, 2)
    assert len(listed.items) == 2 and listed.next_cursor
    rest = await service.admin_payments(None, listed.next_cursor, 2)
    assert len(rest.items) == 1 and rest.next_cursor is None
    assert [p.status for p in (await service.admin_payments("review", None, 5)).items] == ["review"]
    page = await service.problems(None, None, 4)
    assert page.next_cursor
    assert len((await service.problems(None, page.next_cursor, 4)).items) == 2


async def test_reconciliation_accepts_a_lost_payment_of_a_held_order(
    db_session: AsyncSession,
) -> None:
    buyer = await make_buyer(db_session)
    placed = await online_order(db_session, buyer)
    await decide(payment_id(placed))
    result = await build_online_payments(db_session).reconcile()
    assert result.new_problems == 1
    assert await one(db_session, "SELECT payment_status FROM orders") == "paid"
    assert [p[0] for p in await problems(db_session)] == ["missing_here"]


async def test_reconciliation_when_the_company_is_away(db_session: AsyncSession) -> None:
    await paid_order(db_session)
    set_payment_provider(Broken())
    result = await build_online_payments(db_session).reconcile(await staff(db_session))
    assert (result.checked, result.new_problems) == (0, 0)
    assert result.unreachable >= 2


async def provider_forgets(pid: str, **changes: Any) -> None:
    """Change the fake company's books behind our back."""
    import json

    from app.core.redis import get_redis

    raw = await get_redis().get(f"fakepay:{pid}")
    record = json.loads(str(raw))
    record.update(changes)
    await get_redis().set(f"fakepay:{pid}", json.dumps(record))
