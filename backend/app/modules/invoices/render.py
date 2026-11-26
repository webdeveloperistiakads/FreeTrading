"""Turns InvoiceData into one self-contained HTML document (templates/invoice/invoice.html).

Phase: 4

Fonts are embedded as data: links, so the PDF renderer needs no network and no installed fonts.
"""

import base64
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import barcode
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import get_settings
from app.modules.invoices.schemas import InvoiceData
from app.modules.invoices.words import amount_in_words

TEMPLATES = Path(__file__).resolve().parents[2] / "templates" / "invoice"

# Legal details printed on every invoice. PLACEHOLDERS, the same as the website's
# frontend/src/config/company.ts: replace both with the real company details before launch.
COMPANY = {
    "legal_name": "Freya Trading Ltd.",
    "address": "House 8, Road 11, Banani, Dhaka 1213, Bangladesh",
    "trade_licence": "TRAD/DNCC/012345/2026",
    "bin": "004567891-0101",
    "phone": "09612-345678",
}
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


def barcode_bars(text: str) -> tuple[list[tuple[int, int]], int]:
    """Code 128 bars as (x, width) runs, and the total width in modules."""
    modules: str = barcode.get_barcode_class("code128")(text).build()[0]
    bars: list[tuple[int, int]] = []
    x = 0
    while x < len(modules):
        end = x
        while end < len(modules) and modules[end] == modules[x]:
            end += 1
        if modules[x] == "1":
            bars.append((x, end - x))
        x = end
    return bars, len(modules)


def invoice_html(number: str, issued_at_text: str | None, data: InvoiceData) -> str:
    zone = ZoneInfo(get_settings().TIMEZONE)
    bars, width = barcode_bars(data.order_number)
    return _env.get_template("invoice.html").render(
        number=number,
        issued=issued_at_text or data.placed_at.astimezone(zone).strftime("%d %b %Y"),
        d=data,
        company={
            **COMPANY,
            "email": get_settings().support_email,
            "website": get_settings().site_domain,
        },
        status_label=STATUS_LABELS[data.status],
        phone=phone_text(data.customer_phone),
        words=amount_in_words(data.total_poisha),
        money=money,
        bars=bars,
        bar_width=width,
        fonts=_fonts(),
    )
