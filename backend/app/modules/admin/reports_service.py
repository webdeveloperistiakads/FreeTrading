"""Reports and CSV exports for the admin. Reads only (from the read replica when one is set).

Phase: 6
"""

import csv
import io
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.money import format_tk
from app.modules.admin.schemas import ReportSummary, TopRow
from app.modules.admin.service import day_start
from app.modules.catalog.service import CatalogService
from app.modules.ledger.service import LedgerService
from app.modules.orders.service import OrdersService
from app.modules.sellers.service import SellersService

MAX_DAYS = 366
DEFAULT_DAYS = 30
EXPORT_LIMIT = 20_000
TOP = 5

ORDER_COLUMNS = [
    "order",
    "placed_at",
    "status",
    "payment",
    "district",
    "subtotal_poisha",
    "discount_poisha",
    "delivery_fee_poisha",
    "total_poisha",
]
LEDGER_COLUMNS = [
    "created_at",
    "shop",
    "type",
    "order",
    "amount_poisha",
    "available_at",
    "note",
]


def safe_cell(value: object) -> object:
    """Text that a spreadsheet would run as a formula gets a quote in front."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def to_csv(columns: list[str], rows: list[list[object]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    writer.writerows([safe_cell(v) for v in row] for row in rows)
    return out.getvalue()


class ReportsService:
    def __init__(
        self,
        orders: OrdersService,
        catalog: CatalogService,
        sellers: SellersService,
        ledger: LedgerService,
    ) -> None:
        self.orders = orders
        self.catalog = catalog
        self.sellers = sellers
        self.ledger = ledger

    @staticmethod
    def period(since: date | None, until: date | None) -> tuple[date, date, datetime, datetime]:
        """Both days included, in Dhaka time. The last 30 days when nothing is given."""
        today = datetime.now(ZoneInfo(get_settings().TIMEZONE)).date()
        last = until or today
        first = since or last - timedelta(days=DEFAULT_DAYS - 1)
        if first > last or (last - first).days >= MAX_DAYS:
            raise AppError("invalid_period", f"Choose a period of 1 to {MAX_DAYS} days.", 400)
        return first, last, day_start(first), day_start(last + timedelta(days=1))

    async def summary(self, since: date | None, until: date | None) -> ReportSummary:
        first, last, start, end = self.period(since, until)
        data = await self.orders.sales_report(start, end)
        commission = await self.ledger.commission_between(start, end)
        shops = await self.sellers.contacts(list(data.sales_by_seller))
        names = await self.catalog.top_category_names(list(data.sales_by_variant))
        categories: dict[str, int] = {}
        for variant, amount in data.sales_by_variant.items():
            name = names.get(variant, "Other")
            categories[name] = categories.get(name, 0) + amount

        def top(values: dict[str, int]) -> list[TopRow]:
            ordered = sorted(values.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP]
            return [TopRow(name=n, sales_poisha=v, sales_display=format_tk(v)) for n, v in ordered]

        parcels = sum(data.parcels.values())

        def rate(status: str) -> float:
            return round(data.parcels.get(status, 0) * 100 / parcels, 1) if parcels else 0.0

        return ReportSummary(
            since=first,
            until=last,
            orders=data.orders,
            gmv_poisha=data.gmv_poisha,
            gmv_display=format_tk(data.gmv_poisha),
            commission_poisha=commission,
            commission_display=format_tk(commission),
            parcels=parcels,
            parcels_by_status=data.parcels,
            delivered_rate=rate("delivered"),
            cancelled_rate=rate("cancelled"),
            top_categories=top(categories),
            top_sellers=top(
                {shops[s].shop_name: v for s, v in data.sales_by_seller.items() if s in shops}
            ),
        )

    async def orders_csv(self, since: date | None, until: date | None) -> str:
        _, _, start, end = self.period(since, until)
        return to_csv(ORDER_COLUMNS, await self.orders.export_orders(start, end, EXPORT_LIMIT))

    async def ledger_csv(self, since: date | None, until: date | None) -> str:
        _, _, start, end = self.period(since, until)
        return to_csv(LEDGER_COLUMNS, await self.ledger.export_entries(start, end, EXPORT_LIMIT))
