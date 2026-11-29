"""Business rules for invoices; the only place other modules may call.

Phase: 4

One invoice per order, made inside the checkout transaction with the next number from the
database sequence. The PDF is built afterwards (Celery task, or on first download) and kept in
private storage. When part of an order is cancelled the same invoice is rebuilt with the new
amounts.
"""

import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.core.company import get_company
from app.core.config import get_settings
from app.core.db_limits import outside_wait
from app.integrations.pdf import get_pdf_renderer
from app.integrations.storage import get_storage
from app.modules.invoices.exceptions import InvoiceNotFound, InvoiceUnavailable
from app.modules.invoices.models import Invoice
from app.modules.invoices.render import invoice_html
from app.modules.invoices.repository import InvoicesRepository
from app.modules.invoices.schemas import InvoiceData

PRIVATE_PREFIX = "private/invoices/"
BUILD_ATTEMPTS = 3
VAT_KEY = "vat_rate_bps"
# Reads what the invoice prints, as the order is now.
DataLoader = Callable[[], Awaitable[InvoiceData]]


def format_invoice_number(sequence: int, when: datetime) -> str:
    year = when.astimezone(ZoneInfo(get_settings().TIMEZONE)).year
    return f"FT-INV-{year}-{sequence:06d}"


class InvoicesService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: InvoicesRepository) -> None:
        self.repo = repo

    async def create(self, order_id: uuid.UUID, totals: dict[str, Any]) -> str:
        """Issue the invoice of a new order. `totals` is the money snapshot (poisha)."""
        now = datetime.now(UTC)
        number = format_invoice_number(await self.repo.next_number(), now)
        company = get_company()
        if company.VAT_ENABLED:
            # the tax rate of the day the invoice is issued; turning VAT on or off later never
            # changes an invoice that already exists
            totals = {**totals, VAT_KEY: company.VAT_RATE_BPS}
        await self.repo.add(Invoice(order_id=order_id, number=number, totals=totals, issued_at=now))
        return number

    async def numbers_for(self, order_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        return await self.repo.numbers_for(order_ids)

    async def vat_rate(self, order_id: uuid.UUID) -> int | None:
        """The VAT rate (basis points) of this order's invoice, or None when it shows no VAT."""
        invoice = await self.repo.for_order(order_id)
        return invoice.totals.get(VAT_KEY) if invoice else None

    async def update_totals(self, order_id: uuid.UUID, totals: dict[str, Any]) -> None:
        """The order changed (a parcel was cancelled or delivered): the old PDF is out of date.
        The revision number lets a build that is running right now notice the change."""
        invoice = await self.repo.for_order(order_id, lock=True)
        if invoice is None:
            return
        kept = {k: v for k, v in invoice.totals.items() if k == VAT_KEY}
        invoice.totals = {**totals, **kept, "revision": invoice.totals.get("revision", 0) + 1}
        invoice.pdf_key = None
        await self.repo.flush()

    async def ensure_pdf(self, order_id: uuid.UUID, load: DataLoader) -> tuple[str, str]:
        """(invoice number, storage key of its PDF), building the PDF when there is none.

        No row is locked while the PDF is rendered (that takes seconds, and a cancellation or
        another download must not wait for it). The row is locked only to save the key; if the
        order changed in the meantime, the file is thrown away and built again.
        """
        storage = get_storage()
        for _ in range(BUILD_ATTEMPTS):
            invoice = await self.repo.for_order(order_id)
            if invoice is None:
                raise InvoiceNotFound
            if invoice.pdf_key and await storage.size(invoice.pdf_key) is not None:
                return invoice.number, invoice.pdf_key
            number = invoice.number
            revision = invoice.totals.get("revision", 0)
            issued = invoice.issued_at.astimezone(ZoneInfo(get_settings().TIMEZONE))
            # read the order after the revision, so a later change is always noticed
            html = invoice_html(
                number,
                issued.strftime("%d %b %Y"),
                await load(),
                invoice.totals.get(VAT_KEY),
            )
            await outside_wait(self.repo.session)
            try:
                pdf = await get_pdf_renderer().render(html)
            except Exception as exc:
                raise InvoiceUnavailable from exc
            # a random part: the key cannot be guessed from the invoice number
            key = f"{PRIVATE_PREFIX}{number}-{uuid.uuid4().hex}.pdf"
            await storage.put(key, pdf, "application/pdf")
            locked = await self.repo.for_order(order_id, lock=True)
            if locked is None or locked.totals.get("revision", 0) != revision:
                await storage.delete(key)
                continue
            if locked.pdf_key and await storage.size(locked.pdf_key) is not None:
                await storage.delete(key)  # another build finished first
                return number, locked.pdf_key
            locked.pdf_key = key
            await self.repo.flush()
            return number, key
        raise InvoiceUnavailable

    async def download_link(self, order_id: uuid.UUID, load: DataLoader) -> tuple[str, str, int]:
        """(invoice number, signed link, seconds it works)."""
        number, key = await self.ensure_pdf(order_id, load)
        seconds = get_settings().SIGNED_URL_SECONDS
        url = await get_storage().presign_get(key, seconds, f"Freya-Invoice-{number}.pdf")
        return number, url, seconds
