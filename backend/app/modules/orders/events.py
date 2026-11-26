"""Event handlers for orders.

Phase: 4

order_placed   text the customer, note each shop, build the invoice PDF
order_changed  rebuild the invoice PDF when the amounts changed

They run after the database commit. Slow work goes to Celery; if the queue cannot be reached the
failure is logged (core/events.py) and the order stays placed. The PDF is then built on the first
download.
"""

import logging
from typing import Any

from app.core import events
from app.core.config import get_settings
from app.modules.orders.service import MONEY_MOVES, ORDER_CHANGED, ORDER_PLACED
from app.workers.tasks.invoices import build_invoice_pdf
from app.workers.tasks.sms import send_sms

logger = logging.getLogger("freya.orders")

ORDER_SMS = "Freya: order {number} placed. Total {total}, cash on delivery. Track: {track}"


async def text_customer(payload: dict[str, Any]) -> None:
    send_sms.delay(
        payload["phone"],
        ORDER_SMS.format(
            number=payload["number"],
            total=payload["total_display"],
            track=get_settings().site_link("/track"),
        ),
    )


async def notify_sellers(payload: dict[str, Any]) -> None:
    """Shops have no phone or email on file until seller accounts arrive (Phase 5). The
    checkout transaction wrote one notification row per shop; here it is only logged."""
    for parcel in payload["seller_order_numbers"]:
        logger.info("new order for a shop", extra={"seller_order": parcel})


async def queue_invoice(payload: dict[str, Any]) -> None:
    build_invoice_pdf.delay(payload["order_id"])


async def rebuild_invoice(payload: dict[str, Any]) -> None:
    if payload["status"] in MONEY_MOVES:
        build_invoice_pdf.delay(payload["order_id"])


def register_event_handlers() -> None:
    events.subscribe(ORDER_PLACED, text_customer)
    events.subscribe(ORDER_PLACED, notify_sellers)
    events.subscribe(ORDER_PLACED, queue_invoice)
    events.subscribe(ORDER_CHANGED, rebuild_invoice)
