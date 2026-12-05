"""Business rule tests for invoices: numbers, the document, private storage, signed links."""

import subprocess
import tempfile
import uuid
from datetime import UTC, datetime
from functools import partial
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.barcode import barcode_bars
from app.core.storage_urls import sign_local_download
from app.integrations.pdf import get_pdf_renderer, set_pdf_renderer
from app.integrations.pdf.base import PdfRenderer, PdfRenderError
from app.integrations.pdf.chromium import ChromiumRenderer
from app.integrations.pdf.fake import FakePdfRenderer
from app.integrations.storage import get_storage, set_storage
from app.integrations.storage.local import LocalStorage
from app.modules.invoices.dependencies import build_invoices_service
from app.modules.invoices.exceptions import InvoiceNotFound, InvoiceUnavailable
from app.modules.invoices.render import money, phone_text
from app.modules.invoices.service import format_invoice_number
from app.modules.invoices.words import amount_in_words
from app.modules.orders.dependencies import build_orders_service
from tests.factories.checkout import fill, make_buyer, order


@pytest.mark.parametrize(
    ("taka", "words"),
    [
        (1210, "One thousand two hundred ten taka only."),
        (21, "Twenty-one taka only."),
        (0, "Zero taka only."),
        (482_350, "Four lakh eighty-two thousand three hundred fifty taka only."),
        (12_500_000, "One crore twenty-five lakh taka only."),
    ],
)
def test_amount_in_words(taka: int, words: str) -> None:
    assert amount_in_words(taka * 100) == words


def test_formatting() -> None:
    assert amount_in_words(121_050).endswith("ten taka and fifty paisa only.")
    assert money(123_456_700) == "৳12,34,567.00"
    assert money(-5000) == "−৳50.00"
    assert phone_text("+8801712345678") == "+880 1712 345 678"
    bars, width = barcode_bars("FT-261126-4821")
    assert bars[0][0] == 0 and sum(bars[-1]) <= width
    # the year follows Dhaka time
    assert format_invoice_number(123, datetime(2026, 12, 31, 19, 0, tzinfo=UTC)) == (
        "FT-INV-2027-000123"
    )


async def placed(session: AsyncSession) -> uuid.UUID:
    buyer = await make_buyer(session)
    await fill(session, buyer)
    number = (await order(session, buyer)).order_number
    value = await session.scalar(text("SELECT id FROM orders WHERE number = :n"), {"n": number})
    assert isinstance(value, uuid.UUID)
    return value


async def test_numbers_go_up_and_totals_are_saved(db_session: AsyncSession) -> None:
    await placed(db_session)
    row = (await db_session.execute(text("SELECT number, totals, pdf_key FROM invoices"))).one()
    assert row.totals["total_poisha"] == 125_000 and row.pdf_key is None
    service = build_invoices_service(db_session)
    second = uuid.UUID(str(await db_session.scalar(text("SELECT order_id FROM invoices"))))
    assert await service.numbers_for([second]) == {second: row.number}
    assert await service.numbers_for([]) == {}


async def test_the_pdf_is_built_once_and_again_after_a_change(
    db_session: AsyncSession, fake_pdf: list[str]
) -> None:
    order_id = await placed(db_session)
    orders = build_orders_service(db_session)
    key = await orders.build_invoice(order_id)
    assert await orders.build_invoice(order_id) == key and len(fake_pdf) == 1
    html = fake_pdf[0]
    assert "Steel kettle" in html and "Authorised by Freya Trading" in html
    assert "font-family: Signature" in html and "data:font/woff;base64," in html
    await build_invoices_service(db_session).update_totals(order_id, {"total_poisha": 1})
    assert await orders.build_invoice(order_id) != key and len(fake_pdf) == 2


async def test_customer_text_is_escaped(db_session: AsyncSession, fake_pdf: list[str]) -> None:
    order_id = await placed(db_session)
    await db_session.execute(
        text("UPDATE orders SET ship_line = :v"), {"v": "<img src=http://evil.test/x>"}
    )
    db_session.expire_all()
    await build_orders_service(db_session).build_invoice(order_id)
    assert "<img src=" not in fake_pdf[0] and "&lt;img" in fake_pdf[0]


async def test_no_invoice_and_a_failing_renderer(db_session: AsyncSession) -> None:
    order_id = await placed(db_session)
    orders = build_orders_service(db_session)
    load = partial(orders.invoice_data, order_id)
    service = build_invoices_service(db_session)
    with pytest.raises(InvoiceNotFound):
        await service.ensure_pdf(uuid.uuid4(), load)

    class Broken(PdfRenderer):
        async def render(self, html: str) -> bytes:
            raise PdfRenderError("no engine")

    set_pdf_renderer(Broken())
    with pytest.raises(InvoiceUnavailable):
        await service.ensure_pdf(order_id, load)
    await service.update_totals(uuid.uuid4(), {})  # unknown order: nothing to do


async def test_an_order_that_changes_during_the_build_is_built_again(
    db_session: AsyncSession,
) -> None:
    order_id = await placed(db_session)
    service = build_invoices_service(db_session)
    builds: list[str] = []

    class ChangesOnce(PdfRenderer):
        async def render(self, html: str) -> bytes:
            builds.append(html)
            if len(builds) == 1:  # a parcel is cancelled while the first PDF is being made
                await service.update_totals(order_id, {"total_poisha": 1})
            return b"%PDF-1.4 " + str(len(builds)).encode()

    set_pdf_renderer(ChangesOnce())
    key = await build_orders_service(db_session).build_invoice(order_id)
    assert len(builds) == 2
    assert await get_storage().get(key) == b"%PDF-1.4 2"

    class AlwaysChanges(PdfRenderer):
        async def render(self, html: str) -> bytes:
            await service.update_totals(order_id, {"total_poisha": 2})
            return b"%PDF"

    await service.update_totals(order_id, {"total_poisha": 3})
    set_pdf_renderer(AlwaysChanges())
    with pytest.raises(InvoiceUnavailable):
        await build_orders_service(db_session).build_invoice(order_id)


async def test_the_first_finished_build_wins(db_session: AsyncSession) -> None:
    order_id = await placed(db_session)
    orders = build_orders_service(db_session)
    winner: list[str] = []

    class Overtaken(PdfRenderer):
        async def render(self, html: str) -> bytes:
            set_pdf_renderer(FakePdfRenderer())
            winner.append(await orders.build_invoice(order_id))
            return b"%PDF slow"

    set_pdf_renderer(Overtaken())
    assert await orders.build_invoice(order_id) == winner[0]


async def test_local_signed_download(db_client: httpx.AsyncClient) -> None:
    with tempfile.TemporaryDirectory() as folder:
        await _download_checks(db_client, folder)


async def _download_checks(db_client: httpx.AsyncClient, folder: str) -> None:
    set_storage(LocalStorage(folder))
    await get_storage().put("private/invoices/a.pdf", b"%PDF-1.4", "application/pdf")
    url = await get_storage().presign_get("private/invoices/a.pdf", 300, "Freya-Invoice-1.pdf")
    parts = urlsplit(url)
    path = f"{parts.path}?{parts.query}"
    r = await db_client.get(path)
    assert r.status_code == 200 and r.content == b"%PDF-1.4"
    assert r.headers["content-disposition"] == 'attachment; filename="Freya-Invoice-1.pdf"'
    query = {k: v[0] for k, v in parse_qs(parts.query).items()}
    forged = await db_client.get(parts.path, params={**query, "sig": "0" * 64})
    assert forged.status_code == 403
    expired = sign_local_download("private/invoices/a.pdf", "a.pdf", -1)
    parts = urlsplit(expired)
    assert (await db_client.get(f"{parts.path}?{parts.query}")).status_code == 403
    missing = urlsplit(sign_local_download("private/invoices/none.pdf", "a.pdf", 60))
    assert (await db_client.get(f"{missing.path}?{missing.query}")).status_code == 404


async def test_browser_renderer_reports_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.integrations.pdf.chromium.find_browser", lambda: None)
    with pytest.raises(PdfRenderError):
        await ChromiumRenderer().render("<p>x</p>")
    monkeypatch.setattr("app.integrations.pdf.chromium.find_browser", lambda: "browser")

    def fail(*args: Any, **kwargs: Any) -> None:
        raise subprocess.TimeoutExpired("browser", 60)

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(PdfRenderError):
        await ChromiumRenderer().render("<p>x</p>")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: None)  # "ran" but wrote nothing
    with pytest.raises(PdfRenderError):
        await ChromiumRenderer().render("<p>x</p>")


def test_renderer_choice(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    set_pdf_renderer(None)
    for name, kind in (
        ("fake", "FakePdfRenderer"),
        ("chromium", "ChromiumRenderer"),
        ("weasyprint", "WeasyPrintRenderer"),
    ):
        monkeypatch.setattr(get_settings(), "PDF_RENDERER", name)
        assert type(get_pdf_renderer()).__name__ == kind
    monkeypatch.setattr(get_settings(), "PDF_RENDERER", "auto")
    monkeypatch.setattr("app.integrations.pdf.weasyprint_available", lambda: False)
    assert type(get_pdf_renderer()).__name__ == "ChromiumRenderer"
    monkeypatch.setattr(get_settings(), "ENV", "production")
    assert type(get_pdf_renderer()).__name__ == "WeasyPrintRenderer"
