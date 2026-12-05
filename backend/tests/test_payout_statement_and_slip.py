"""The payout statement PDF, the return number on money movements, and the packing slip.

Phase: seller center
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.company import get_company
from app.integrations.pdf import set_pdf_renderer
from app.integrations.pdf.base import PdfRenderer, PdfRenderError
from app.integrations.pdf.chromium import ChromiumRenderer, find_browser
from app.integrations.pdf.weasy import WeasyPrintRenderer, weasyprint_available
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.ledger.models import Payout
from app.modules.ledger.schemas import AdjustmentIn
from app.modules.ledger.service import return_number_of
from app.modules.ledger.statement import percent, statement_html
from app.modules.returns.dependencies import build_return_requests
from app.modules.returns.schemas import ReturnIn, ReturnItemIn
from app.modules.sellers.exceptions import PermissionMissing
from app.modules.shipping.dependencies import build_shipments_service
from conftest import LoggedIn
from tests.factories.checkout import advance
from tests.factories.money import (
    entries,
    placed,
    staff,
    verified_account,
)
from tests.factories.phase7 import received_parcel
from tests.factories.seller import ShopWorld, booked, make_world, one, place, staff_context


def days_ago(n: float) -> datetime:
    return datetime.now(UTC) - timedelta(days=n)


async def give_back(session: AsyncSession, world: ShopWorld, number: str, item: uuid.UUID) -> str:
    """The customer returns one unit, the shop approves and receives it. Returns FT-R-..."""
    returns = build_return_requests(session)
    made = await returns.create(
        world.buyer.user_id,
        ReturnIn(
            seller_order_number=number,
            items=[ReturnItemIn(order_item_id=item, qty=1)],
            reason="changed_mind",
            description="Not what I wanted.",
        ),
        uuid.uuid4().hex,
    )
    await returns.seller_decide(world.context, made.number, True)
    await returns.seller_receive(world.context, made.number)
    return made.number


async def pay(session: AsyncSession, world: ShopWorld, run_date: date) -> Payout:
    ledger = build_ledger_service(session)
    await ledger.run_payouts(run_date=run_date)
    payout_id = await one(
        session,
        "SELECT id FROM payouts WHERE seller_id = :s AND run_date = :d",
        s=world.context.seller_id,
        d=run_date,
    )
    assert payout_id is not None
    found = await ledger.repo.payout(payout_id)
    assert found is not None
    return found


async def ledger_sum(session: AsyncSession, world: ShopWorld, where: str) -> int:
    return int(
        await one(
            session,
            "SELECT coalesce(sum(amount_poisha), 0) FROM seller_ledger_entries "  # noqa: S608
            f"WHERE seller_id = :s AND {where}",
            s=world.context.seller_id,
        )
    )


# ---------------------------------------------------------------------- the return number
async def test_a_returned_refund_names_its_return_and_moves_the_same_money(
    db_session: AsyncSession,
) -> None:
    world = await make_world(db_session)
    number, item = await received_parcel(db_session, world, qty=2)
    return_number = await give_back(db_session, world, number, item)

    assert await entries(db_session, world.context.seller_id) == [
        ("sale", 200_000),
        ("commission", -20_000),
        ("refund", -100_000),
        ("commission", 10_000),
    ]
    ledger = build_ledger_service(db_session)
    assert (await ledger.balance(world.context.seller_id)).total_poisha == 90_000
    page = await ledger.seller_entries(
        world.context, kind=None, since=None, until=None, cursor=None, limit=20
    )
    named = {(e.type, e.amount_poisha): e.return_number for e in page.items}
    assert named == {
        ("refund", -100_000): return_number,
        ("commission", 10_000): return_number,
        ("commission", -20_000): None,
        ("sale", 200_000): None,
    }
    back = next(e for e in page.items if e.amount_poisha == 10_000)
    assert back.note == f"Commission returned on a refund of order {number}, return {return_number}"


def test_only_the_systems_own_notes_are_read_as_a_return_number() -> None:
    assert return_number_of("refund", "Refund on order FT-1-A: Return FT-R-000007") == "FT-R-000007"
    assert return_number_of("commission", "Commission returned on a refund of order FT-1-A") is None
    # words a person typed
    assert (
        return_number_of("refund", "Refund on order FT-1-A: see Return FT-R-000009 maybe") is None
    )
    assert return_number_of("adjustment", "Refund on order FT-1-A: Return FT-R-000009") is None
    assert return_number_of("sale", None) is None


# ---------------------------------------------------------------------- the statement
async def two_payouts(session: AsyncSession, world: ShopWorld) -> tuple[Payout, Payout, str, str]:
    """A first payout of one order; then a second with an order, a returned unit, a correction,
    and one parcel still inside the return window."""
    await verified_account(session, world)
    first_order, _ = await received_parcel(session, world, at=days_ago(20))
    ledger = build_ledger_service(session)
    today = datetime.now(UTC).date()
    first = await pay(session, world, today - timedelta(days=7))
    second_order, item = await received_parcel(session, world, qty=2, at=days_ago(8))
    await received_parcel(session, world, at=days_ago(1))  # not payable yet
    fresh, fresh_item = await received_parcel(session, world, at=days_ago(2))
    return_number = await give_back(session, world, fresh, fresh_item)
    await ledger.adjust(
        world.context.seller_id,
        AdjustmentIn(amount_poisha=5_000, note="Goodwill"),
        await staff(session),
        uuid.uuid4().hex,
    )
    second = await pay(session, world, today)
    await session.refresh(first)  # the later steps expired it
    return first, second, second_order, return_number


async def test_the_statement_totals_equal_the_ledger(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    first, second, second_order, return_number = await two_payouts(db_session, world)
    ledger = build_ledger_service(db_session)

    old = await ledger.statement(first)
    assert old.first and old.carried_poisha == 0 and old.kept_back_poisha == 0
    assert [(o.goods_poisha, o.commission_poisha, o.owed_poisha) for o in old.orders] == [
        (100_000, -10_000, 90_000)
    ]
    assert old.total_poisha == first.amount_poisha == 90_000

    two = await ledger.statement(second)
    # 180,000 of the new order, -90,000 of the returned unit, 5,000 correction
    assert [o.number for o in two.orders] == [second_order]
    assert two.orders[0].cash_collected_poisha
    assert [(r.return_number, r.refund_poisha, r.commission_back_poisha) for r in two.returns] == [
        (return_number, -100_000, 10_000)
    ]
    assert two.other_total == 5_000 and two.carried_poisha == 0
    for statement, payout in ((old, first), (two, second)):
        paid = -await ledger_sum(db_session, world, f"ref = 'payout:{payout.id}'")
        assert statement.total_poisha == paid == payout.amount_poisha
        assert (
            statement.carried_poisha
            + statement.orders_total
            + statement.returns_total
            + statement.other_total
            - statement.kept_back_poisha
            == paid
        )
    # every entry that is not a payout and is payable by now is on exactly one statement
    on_statements = sum(s.orders_total + s.returns_total + s.other_total for s in (old, two))
    assert on_statements == await ledger_sum(
        db_session, world, "type <> 'payout' AND available_at <= clock_timestamp()"
    )


async def test_money_held_for_a_pending_refund_shows_as_kept_back(
    db_session: AsyncSession,
) -> None:
    world = await make_world(db_session)
    await verified_account(db_session, world)
    await received_parcel(db_session, world, qty=3, at=days_ago(20))
    ledger = build_ledger_service(db_session)
    # a charge that only counts later: the whole balance is below what is available
    await ledger.repo.add_entry(
        seller_id=world.context.seller_id,
        type="adjustment",
        amount_poisha=-70_000,
        available_at=datetime.now(UTC) + timedelta(days=3),
        note="Held",
    )
    payout = await pay(db_session, world, datetime.now(UTC).date())
    assert payout.amount_poisha == 200_000
    statement = await ledger.statement(payout)
    assert statement.kept_back_poisha == 70_000 and statement.total_poisha == 200_000
    assert "Kept back" in statement_html(statement)
    # what stayed behind is carried to the next statement
    await ledger.repo.add_entry(
        seller_id=world.context.seller_id,
        type="adjustment",
        amount_poisha=60_000,
        available_at=datetime.now(UTC),
        note="Extra",
    )
    after = await ledger.statement(
        await pay(db_session, world, datetime.now(UTC).date() + timedelta(days=1))
    )
    assert (after.carried_poisha, after.other_total, after.kept_back_poisha) == (
        70_000,
        60_000,
        70_000,
    )
    assert after.orders == [] and after.total_poisha == 60_000


async def test_the_page_names_the_company_and_hides_the_account(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch, fake_pdf: list[str]
) -> None:
    monkeypatch.setenv("COMPANY_LEGAL_NAME", "Freya Trading Limited")
    monkeypatch.setenv("COMPANY_TRADE_LICENCE", "TL-42")
    get_company.cache_clear()
    world = await make_world(db_session)
    _, second, second_order, return_number = await two_payouts(db_session, world)
    service = build_ledger_service(db_session)
    name, pdf = await service.seller_statement(world.context, second.id)
    assert name.startswith("Freya-Statement-") and name.endswith(".pdf") and pdf[:4] == b"%PDF"
    page = fake_pdf[-1]
    for text in (
        "Freya Trading Limited",
        "TL-42",
        second_order,
        return_number,
        "Commission 10%",
        "••••5678",
        "৳950.00",  # 180,000 - 90,000 + 5,000 poisha
    ):
        assert text in page, text
    assert "01712345678" not in page
    with pytest.raises(PermissionMissing):
        await service.seller_statement(staff_context(world.context, orders=True), second.id)


def test_a_rate_is_written_without_needless_zeros() -> None:
    assert [percent(b) for b in (1000, 1250, 1205, 5, 0)] == [
        "10%",
        "12.5%",
        "12.05%",
        "0.05%",
        "0%",
    ]


async def test_a_shop_gets_only_its_own_statement(
    seller_user: LoggedIn, db_session: AsyncSession
) -> None:
    world = await make_world(db_session, seller_user.user.id)
    await verified_account(db_session, world)
    await received_parcel(db_session, world, at=days_ago(20))
    today = datetime.now(UTC).date()
    mine = await pay(db_session, world, today)
    other = await make_other_payout(db_session, world, today)
    http = seller_user.client

    listed = (await http.get("/api/v1/seller/payouts")).json()["items"]
    assert [(p["id"], p["has_statement"]) for p in listed] == [(str(mine.id), True)]
    ok = await http.get(f"/api/v1/seller/payouts/{mine.id}/statement")
    assert ok.status_code == 200 and ok.content[:4] == b"%PDF"
    assert ok.headers["content-type"] == "application/pdf"
    assert ok.headers["content-disposition"].startswith('attachment; filename="Freya-Statement-')
    assert "no-store" in ok.headers["cache-control"]
    for payout_id in (other, uuid.uuid4()):
        refused = await http.get(f"/api/v1/seller/payouts/{payout_id}/statement")
        assert refused.status_code == 404
        assert refused.json()["error"]["code"] == "payout_not_found"

    set_pdf_renderer(Broken())
    failed = await http.get(f"/api/v1/seller/payouts/{mine.id}/statement")
    assert failed.status_code == 503 and failed.json()["error"]["code"] == "pdf_unavailable"


async def make_other_payout(session: AsyncSession, world: ShopWorld, day: date) -> uuid.UUID:
    """A payout of the other shop."""
    payout = Payout(
        seller_id=world.other.seller_id,
        amount_poisha=100_000,
        method="bkash",
        account={"type": "bkash", "account_name": "Other", "account_number": "01812345678"},
        status="pending",
        run_date=day,
    )
    session.add(payout)
    await session.flush()
    return payout.id


class Broken(PdfRenderer):
    async def render(self, html: str) -> bytes:
        raise PdfRenderError("no engine here")


# ---------------------------------------------------------------------- the packing slip
async def test_the_slip_hides_the_phone_except_at_the_courier_handover(
    db_session: AsyncSession, fake_pdf: list[str]
) -> None:
    world = await make_world(db_session)
    number = await placed(db_session, world, qty=3)
    service = build_shipments_service(db_session)
    name, pdf = await service.packing_slip(world.context, number)
    assert name == f"Freya-Packing-slip-{number}.pdf" and pdf[:4] == b"%PDF"
    page = fake_pdf[-1]
    phone = await one(
        db_session,
        "SELECT o.ship_phone FROM orders o JOIN seller_orders s ON s.order_id = o.id "
        "WHERE s.number = :n",
        n=number,
    )
    local = "0" + phone[4:]
    assert number in page and "<rect" in page and "Rafiq Hasan" in page
    assert "Not booked yet" in page and "Cash to collect Tk " in page and "•" in page
    assert local not in page and phone not in page
    await advance(db_session, number, "confirmed", "packed")
    await service.packing_slip(world.context, number)
    assert local in fake_pdf[-1]


async def test_the_slip_names_the_courier_and_a_cancelled_order(
    db_session: AsyncSession, fake_pdf: list[str]
) -> None:
    world = await make_world(db_session)
    number = await booked(db_session, world)
    service = build_shipments_service(db_session)
    await service.packing_slip(world.context, number)
    assert "Pathao" in fake_pdf[-1] and "Tracking code" in fake_pdf[-1]
    dropped = await placed(db_session, world)
    await advance(db_session, dropped, "cancelled")
    await service.packing_slip(world.context, dropped)
    assert "CANCELLED: do not send this parcel" in fake_pdf[-1]
    assert "Collect nothing" in fake_pdf[-1]


async def test_only_the_shops_own_slip(seller_user: LoggedIn, db_session: AsyncSession) -> None:
    world = await make_world(db_session, seller_user.user.id)
    number = await placed(db_session, world)
    http = seller_user.client
    ok = await http.get(f"/api/v1/seller/orders/{number}/packing-slip")
    assert ok.status_code == 200 and ok.headers["content-type"] == "application/pdf"
    _, theirs = await place(db_session, world)
    refused = await http.get(f"/api/v1/seller/orders/{theirs}/packing-slip")
    assert refused.status_code == 404
    set_pdf_renderer(Broken())
    failed = await http.get(f"/api/v1/seller/orders/{number}/packing-slip")
    assert failed.status_code == 503 and failed.json()["error"]["code"] == "pdf_unavailable"


# ---------------------------------------------------------------------- a real PDF engine
@pytest.fixture
def real_engine() -> Iterator[PdfRenderer]:
    if weasyprint_available():
        engine: PdfRenderer = WeasyPrintRenderer()
    elif find_browser():
        engine = ChromiumRenderer()
    else:
        pytest.skip("no PDF engine on this computer")
    set_pdf_renderer(engine)
    yield engine


async def test_a_real_engine_makes_both_documents(
    db_session: AsyncSession, real_engine: PdfRenderer
) -> None:
    world = await make_world(db_session)
    await verified_account(db_session, world)
    number, _ = await received_parcel(db_session, world, at=days_ago(20))
    payout = await pay(db_session, world, datetime.now(UTC).date())
    _, statement = await build_ledger_service(db_session).seller_statement(world.context, payout.id)
    _, slip = await build_shipments_service(db_session).packing_slip(world.context, number)
    for pdf in (statement, slip):
        assert pdf.startswith(b"%PDF") and len(pdf) > 3_000
