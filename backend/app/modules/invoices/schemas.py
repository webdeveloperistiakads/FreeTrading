"""Data shapes of invoices.

Phase: 4

InvoiceData is everything printed on one invoice. The orders module builds it from the order's
snapshots; this module only renders it. All money is integer poisha.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

InvoiceStatus = Literal["due", "paid", "cancelled"]


@dataclass(frozen=True)
class InvoiceLine:
    title: str
    sku: str
    variant: str
    return_days: int
    qty: int
    unit_price_poisha: int  # before the product discount
    discount_poisha: int  # for the whole line
    amount_poisha: int  # what the customer pays for the line


@dataclass(frozen=True)
class InvoiceData:
    order_number: str
    status: InvoiceStatus
    customer_name: str
    customer_phone: str
    address_line: str
    area: str
    district: str
    zone_label: str
    sellers: list[str]
    parcels: int
    lines: list[InvoiceLine]
    subtotal_poisha: int  # list prices
    discount_poisha: int  # product discounts and voucher
    delivery_poisha: int
    total_poisha: int
    placed_at: datetime
    estimated_delivery: str
    note: str | None = None
    method: str = "cod"
    method_label: str = "Cash on delivery"
    payment_reference: str | None = None  # the payment company's transaction id
