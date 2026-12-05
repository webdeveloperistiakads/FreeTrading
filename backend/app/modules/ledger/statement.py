"""The payout statement: what it shows, and its HTML (templates/statement/statement.html).

All money is whole poisha as the ledger holds it. Nothing here changes an amount.

Phase: seller center
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.company import get_company
from app.core.config import get_settings
from app.modules.invoices.render import company_lines, fonts, money

TEMPLATES = Path(__file__).resolve().parents[2] / "templates" / "statement"

_env = Environment(
    loader=FileSystemLoader(TEMPLATES),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)

STATUS_WORDS = {
    "pending": "Waiting to be sent",
    "processing": "Being sent",
    "paid": "Paid",
    "failed": "Failed: the money went back to the balance",
}
METHOD_WORDS = {"bkash": "bKash", "nagad": "Nagad", "bank": "Bank"}


@dataclass
class OrderLine:
    number: str
    delivered_at: datetime | None
    # None: paid online, so no cash was collected.
    cash_collected_poisha: int | None
    commission_bps: int
    goods_poisha: int = 0
    # negative: taken by Freya
    commission_poisha: int = 0
    # courier charge, or the cash a shop that delivered itself kept
    other_poisha: int = 0

    @property
    def owed_poisha(self) -> int:
        return self.goods_poisha + self.commission_poisha + self.other_poisha


@dataclass
class ReturnLine:
    order_number: str
    at: datetime
    return_number: str | None = None
    # negative: returned to the customer
    refund_poisha: int = 0
    commission_back_poisha: int = 0

    @property
    def net_poisha(self) -> int:
        return self.refund_poisha + self.commission_back_poisha


@dataclass(frozen=True)
class OtherLine:
    at: datetime
    what: str
    amount_poisha: int


@dataclass(frozen=True)
class Statement:
    shop_name: str
    paid_on: date
    period_from: datetime
    # no payout before this one
    first: bool
    status: str
    reference: str | None
    method: str
    account_name: str
    account_number: str  # masked
    orders: list[OrderLine] = field(default_factory=list)
    returns: list[ReturnLine] = field(default_factory=list)
    other: list[OtherLine] = field(default_factory=list)
    carried_poisha: int = 0
    kept_back_poisha: int = 0
    total_poisha: int = 0

    @property
    def goods_total(self) -> int:
        return sum(o.goods_poisha for o in self.orders)

    @property
    def cash_total(self) -> int:
        return sum(o.cash_collected_poisha or 0 for o in self.orders)

    @property
    def commission_total(self) -> int:
        return sum(o.commission_poisha for o in self.orders)

    @property
    def order_other_total(self) -> int:
        return sum(o.other_poisha for o in self.orders)

    @property
    def orders_total(self) -> int:
        return sum(o.owed_poisha for o in self.orders)

    @property
    def refund_total(self) -> int:
        return sum(r.refund_poisha for r in self.returns)

    @property
    def commission_back_total(self) -> int:
        return sum(r.commission_back_poisha for r in self.returns)

    @property
    def returns_total(self) -> int:
        return sum(r.net_poisha for r in self.returns)

    @property
    def other_total(self) -> int:
        return sum(o.amount_poisha for o in self.other)


def percent(bps: int) -> str:
    """1000 -> '10%', 1250 -> '12.5%'."""
    whole, rest = divmod(bps, 100)
    return f"{whole}.{rest:02d}".rstrip("0") + "%" if rest else f"{whole}%"


def statement_html(data: Statement) -> str:
    company = get_company()
    zone = ZoneInfo(get_settings().TIMEZONE)

    def day(when: date | datetime) -> str:
        if isinstance(when, datetime):
            when = when.astimezone(zone)
        return when.strftime("%d %b %Y")

    rates = {o.commission_bps for o in data.orders}
    return _env.get_template("statement.html").render(
        s=data,
        company_name=company.name,
        company_lines=company_lines(company, with_bin=True),
        website=get_settings().site_domain,
        status=STATUS_WORDS.get(data.status, data.status),
        method=METHOD_WORDS.get(data.method, data.method),
        # one rate for every order: it goes into the heading
        rate=percent(rates.pop()) if len(rates) == 1 else None,
        percent=percent,
        money=money,
        day=day,
        fonts=fonts(),
    )
