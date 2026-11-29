"""Turns InvoiceData into one self-contained HTML document (templates/invoice/invoice.html).

Phase: 4

Fonts are embedded as data: links, so the PDF renderer needs no network and no installed fonts.
"""

import base64
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.barcode import barcode_bars
from app.core.company import CompanySettings, get_company, vat_included
from app.core.config import get_settings
from app.modules.invoices.schemas import InvoiceData
from app.modules.invoices.words import amount_in_words

TEMPLATES = Path(__file__).resolve().parents[2] / "templates" / "invoice"

STATUS_LABELS = {"due": "Due on delivery", "paid": "Paid", "cancelled": "Cancelled"}

_env = Environment(
    loader=FileSystemLoader(TEMPLATES),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def _south_asian(whole: int) -> str:
    """1234567 -> '12,34,567'."""
    text = str(whole)
    if len(text) <= 3:
        return text
    head, tail = text[:-3], text[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    groups.insert(0, head)
    return ",".join([*groups, tail])


def money(poisha: int) -> str:
    taka, rest = divmod(abs(poisha), 100)
    sign = "−" if poisha < 0 else ""
    return f"{sign}৳{_south_asian(taka)}.{rest:02d}"


def phone_text(phone: str) -> str:
    """+8801712345678 -> +880 1712 345 678"""
    digits = "".join(c for c in phone if c.isdigit()).removeprefix("880").removeprefix("0")
    return f"+880 {digits[:4]} {digits[4:7]} {digits[7:]}".strip()


@lru_cache
def _fonts() -> dict[str, str]:
    return {
        path.stem.replace("-", "_"): "data:font/woff;base64,"
        + base64.b64encode(path.read_bytes()).decode()
        for path in sorted((TEMPLATES / "fonts").glob("*.woff"))
    }


def company_lines(company: CompanySettings, with_bin: bool) -> list[str]:
    """The lines under the logo. A value that is not set takes its words with it."""
    registration = [
        f"{label} {value}"
        for label, value in (
            ("Trade licence", company.COMPANY_TRADE_LICENCE),
            ("TIN", company.COMPANY_TIN),
            ("BIN", company.COMPANY_BIN if with_bin else ""),
            ("DBID", company.COMPANY_DBID),
        )
        if value
    ]
    contacts = [v for v in (company.COMPANY_SUPPORT_EMAIL, company.COMPANY_HOTLINE) if v]
    lines = [
        company.COMPANY_LEGAL_NAME,
        company.COMPANY_ADDRESS,
        " · ".join(registration),
        " · ".join(contacts),
    ]
    return [line for line in lines if line]


def invoice_html(
    number: str,
    issued_at_text: str | None,
    data: InvoiceData,
    vat_rate_bps: int | None = None,
) -> str:
    company = get_company()
    vat = None
    if vat_rate_bps is not None:
        # shown only: the price already includes it, so no total changes
        vat = {
            "percent": f"{vat_rate_bps // 100}.{vat_rate_bps % 100:02d}".rstrip("0").rstrip("."),
            "amount": money(vat_included(data.total_poisha, vat_rate_bps)),
        }
    online = data.method != "cod"
    status_label = STATUS_LABELS[data.status]
    if online and data.status != "cancelled":
        status_label = "Paid online" if data.status == "paid" else "Awaiting payment"
    zone = ZoneInfo(get_settings().TIMEZONE)
    bars, width = barcode_bars(data.order_number)
    return _env.get_template("invoice.html").render(
        number=number,
        issued=issued_at_text or data.placed_at.astimezone(zone).strftime("%d %b %Y"),
        d=data,
        company={
            "name": company.name,
            "first_word": company.name.partition(" ")[0],
            "other_words": company.name.partition(" ")[2],
            "signed_by": company.COMPANY_LEGAL_NAME or company.name,
            "lines": company_lines(company, with_bin=vat is not None),
            "website": get_settings().site_domain,
        },
        vat=vat,
        status_label=status_label,
        online=online,
        phone=phone_text(data.customer_phone),
        words=amount_in_words(data.total_poisha),
        money=money,
        bars=bars,
        bar_width=width,
        fonts=_fonts(),
    )
