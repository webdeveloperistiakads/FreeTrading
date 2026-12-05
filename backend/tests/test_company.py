"""Company details from settings: tokens in pages, GET /site-info, texts and emails, VAT on the
invoice. Nothing may show a placeholder, and an empty value must take its line with it."""

import json
import re
import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import delete_prefix
from app.core.company import CompanySettings, fill, get_company, vat_included
from app.integrations.sms.parts import sms_parts
from app.modules.auth.events import OTP_SMS
from app.modules.invoices.dependencies import build_invoices_service
from app.modules.invoices.render import company_lines
from app.modules.orders import events as order_events
from app.modules.orders.dependencies import build_orders_service
from scripts import seed
from tests.factories.checkout import fill as fill_cart
from tests.factories.checkout import make_buyer, order

API = "/api/v1"
VALUES = {
    "COMPANY_LEGAL_NAME": "Example Shop Limited",
    "COMPANY_ADDRESS": "1 Test Road, Dhaka",
    "COMPANY_HOTLINE": "09600-000000",
    "COMPANY_WHATSAPP": "01700-000000",
    "COMPANY_SUPPORT_EMAIL": "help@example.test",
    "COMPANY_SELLER_EMAIL": "sellers@example.test",
    "COMPANY_PRIVACY_EMAIL": "privacy@example.test",
    "COMPANY_DBID": "DBID-TEST-1",
    "COMPANY_TRADE_LICENCE": "TL-TEST-2",
    "COMPANY_TIN": "TIN-TEST-3",
    "COMPANY_BIN": "BIN-TEST-4",
}
PLACEHOLDER = re.compile(
    r"\{COMPANY_[A-Z_]+\}|\[(HOTLINE|WHATSAPP NUMBER|SUPPORT EMAIL|SELLER EMAIL|PRIVACY EMAIL"
    r"|OFFICE ADDRESS|DBID NUMBER)\]"
)


def use(monkeypatch: pytest.MonkeyPatch, **values: str) -> None:
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    get_company.cache_clear()


def test_defaults_are_empty_and_blank_means_default(monkeypatch: pytest.MonkeyPatch) -> None:
    company = get_company()
    assert company.name == "Freya Trading" and not company.COMPANY_HOTLINE
    assert (company.VAT_ENABLED, company.VAT_RATE_BPS) == (False, 1500)
    use(monkeypatch, COMPANY_NAME="", VAT_ENABLED="", VAT_RATE_BPS="", COMPANY_HOTLINE="  a\n b ")
    company = get_company()
    assert company.name == "Freya Trading" and company.COMPANY_HOTLINE == "a b"
    assert (company.VAT_ENABLED, company.VAT_RATE_BPS) == (False, 1500)


def test_lines_that_need_an_empty_value_disappear() -> None:
    company = CompanySettings(COMPANY_HOTLINE="123")
    body = {
        "cards": [
            {"title": "Hotline", "text": "{COMPANY_HOTLINE}. Call us."},
            {"title": "Email", "text": "[SUPPORT EMAIL]. Write to us."},
        ],
        "sections": [
            {"title": "Gone", "blocks": [{"p": "DBID: {COMPANY_DBID}"}]},
            {"title": "Stays", "blocks": [{"p": "Plain"}, {"p": "[DBID NUMBER]"}]},
        ],
        "note": {"title": "Hi", "text": "{COMPANY_ADDRESS}"},
        "count": 3,
    }
    assert fill(body, company) == {
        "cards": [{"title": "Hotline", "text": "123. Call us."}],
        "sections": [{"title": "Stays", "blocks": [{"p": "Plain"}]}],
        "count": 3,
    }
    assert fill("Call [HOTLINE]", company) == "Call 123"
    assert fill("Write to {COMPANY_SUPPORT_EMAIL}", company) == ""


@pytest.mark.parametrize(
    ("total", "rate", "vat"),
    [
        (11_500, 1500, 1_500),
        (125_000, 1500, 16_304),  # 16,304.35
        (129_000, 1500, 16_826),  # 16,826.09
        (100, 750, 7),  # 6.98
        (1, 10_000, 1),  # exactly half a paisa goes up
        (23, 1500, 3),
        (0, 1500, 0),
        (125_000, 0, 0),
    ],
)
def test_vat_inside_a_price(total: int, rate: int, vat: int) -> None:
    assert vat_included(total, rate) == vat


async def placed(session: AsyncSession) -> tuple[uuid.UUID, str, uuid.UUID]:
    buyer = await make_buyer(session)
    await fill_cart(session, buyer)
    number = (await order(session, buyer)).order_number
    row = (
        await session.execute(
            text("SELECT id, user_id FROM orders WHERE number = :n"), {"n": number}
        )
    ).one()
    return row.id, number, row.user_id


async def test_the_invoice_without_vat(db_session: AsyncSession, fake_pdf: list[str]) -> None:
    order_id, _, _ = await placed(db_session)
    await build_orders_service(db_session).build_invoice(order_id)
    html = fake_pdf[0]
    assert "Includes VAT" not in html and "All prices include VAT" not in html
    assert "৳1,250.00" in html and "Authorised by Freya Trading" in html
    # nothing is set, so no label stands alone and nothing is made up
    for gone in ("Trade licence ", "TIN ", "BIN ", "DBID ", "Banani", "support@"):
        assert gone not in html, gone
    assert not PLACEHOLDER.search(html)
    assert await build_invoices_service(db_session).vat_rate(order_id) is None


async def test_the_invoice_with_vat(
    db_session: AsyncSession, fake_pdf: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    use(monkeypatch, **VALUES, VAT_ENABLED="true", VAT_RATE_BPS="1500")
    order_id, number, user_id = await placed(db_session)
    orders = build_orders_service(db_session)
    await orders.build_invoice(order_id)
    html = fake_pdf[0]
    assert "Includes VAT (15%)" in html and "৳163.04" in html  # inside ৳1,250.00
    assert "Trade licence TL-TEST-2 · TIN TIN-TEST-3 · BIN BIN-TEST-4 · DBID DBID-TEST-1" in html
    assert "help@example.test · 09600-000000" in html
    assert "Authorised by Example Shop Limited" in html
    total = await db_session.scalar(text("SELECT total_poisha FROM orders"))
    assert total == 125_000  # VAT is shown, never added
    detail = await orders.get_order(user_id, number)
    assert detail.invoice_vat_rate_bps == 1500 and detail.total_poisha == 125_000

    # turning VAT off or changing the rate later does not change an invoice that exists
    use(monkeypatch, VAT_ENABLED="false", VAT_RATE_BPS="500")
    invoices = build_invoices_service(db_session)
    await invoices.update_totals(order_id, {"total_poisha": 125_000})
    assert await invoices.vat_rate(order_id) == 1500
    await orders.build_invoice(order_id)
    assert "Includes VAT (15%)" in fake_pdf[-1]


async def test_a_rate_with_a_fraction(
    db_session: AsyncSession, fake_pdf: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    use(monkeypatch, VAT_ENABLED="true", VAT_RATE_BPS="750")
    order_id, _, _ = await placed(db_session)
    await build_orders_service(db_session).build_invoice(order_id)
    assert "Includes VAT (7.5%)" in fake_pdf[0] and "৳87.21" in fake_pdf[0]
    assert "BIN " not in fake_pdf[0]  # VAT without a registration number: no empty label


def test_invoice_lines_follow_what_is_set() -> None:
    assert company_lines(CompanySettings(), with_bin=True) == []
    company = CompanySettings(**VALUES)  # type: ignore[arg-type]
    assert "BIN" not in company_lines(company, with_bin=False)[2]


async def test_site_info(db_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = (await db_client.get(f"{API}/site-info")).json()
    assert (empty["delivery_inside_poisha"], empty["delivery_outside_poisha"]) == (6000, 12000)
    assert empty["name"] == "Freya Trading" and empty["vat_enabled"] is False
    assert empty["hotline"] == empty["dbid"] == empty["bin"] == ""
    use(monkeypatch, **VALUES)
    response = await db_client.get(f"{API}/site-info")
    body = response.json()
    assert response.headers["cache-control"] == "public, max-age=60"
    assert body["hotline"] == "09600-000000" and body["bin"] == ""  # VAT is off
    use(monkeypatch, VAT_ENABLED="true")
    assert (await db_client.get(f"{API}/site-info")).json()["bin"] == "BIN-TEST-4"


async def test_the_fourteen_footer_pages(
    db_client: httpx.AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert await seed.run_pages(db_session) == 14
    slugs = [p["slug"] for p in json.loads(seed.DATA.read_text(encoding="utf-8"))["pages"]]

    async def read_all() -> str:
        await delete_prefix("content:")
        texts = []
        for slug in slugs:
            response = await db_client.get(f"{API}/pages/{slug}")
            assert response.status_code == 200, slug
            texts.append(response.text)
        return " ".join(texts)

    bare = await read_all()
    assert not PLACEHOLDER.search(bare)
    for gone in ("DBID:", "Call .", "tel:", 'WhatsApp","text', "Email us at", "01338"):
        assert gone not in bare, gone
    use(monkeypatch, **VALUES)
    full = await read_all()
    assert not PLACEHOLDER.search(full)
    for shown in (
        "09600-000000. Call during opening hours.",
        "DBID: DBID-TEST-1",
        "Email privacy@example.test",
        "1 Test Road, Dhaka",
        "tel:09600-000000",
    ):
        assert shown in full, shown


async def test_login_and_order_texts_fit_one_sms(
    monkeypatch: pytest.MonkeyPatch, sms_outbox: list[tuple[str, str]]
) -> None:
    use(monkeypatch, COMPANY_HOTLINE="+8809600-000000")
    assert sms_parts(OTP_SMS.format(company=get_company().name, code="123456")) == 1
    payload: dict[str, Any] = {
        "phone": "+8801712345678",
        "number": "FT-261128-9999",
        "total_display": "Tk 12,34,567.50",
    }
    await order_events.text_customer(payload)
    parcel = {
        "number": "FT-261128-9999-12",
        "courier_name": "Steadfast",
        "tracking_code": "X" * 20,
        "cod_amount_display": "Tk 12,34,567.50",
    }
    for status in order_events.STATUS_SMS:
        await order_events.text_status({**payload, "status": status, "parcels": [parcel]})
    assert "Help: +8809600-000000" in sms_outbox[0][1]
    assert len(sms_outbox) == 1 + len(order_events.STATUS_SMS)
    for _, message in sms_outbox:
        assert sms_parts(message) == 1, message
        assert message.startswith("Freya Trading: ")
    # the hotline is added only while it costs nothing
    use(monkeypatch, COMPANY_HOTLINE="9" * 120)
    await order_events.text_customer(payload)
    assert "Help:" not in sms_outbox[-1][1]
