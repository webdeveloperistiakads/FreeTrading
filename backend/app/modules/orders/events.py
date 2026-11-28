"""Event handlers for orders.

Phase: 4

order_placed   text the customer, build the invoice PDF (shops are told inside checkout)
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
        "order_placed",
    )


async def queue_invoice(payload: dict[str, Any]) -> None:
    build_invoice_pdf.delay(payload["order_id"])


STATUS_SMS = {
    "confirmed": "Freya: your order {number} is confirmed by the shop. Track: {track}",
    "handed_to_courier": "Freya: your order {number} is with {courier}, tracking code {code}. "
    "Track: {track}",
    "out_for_delivery": "Freya: your order {number} is out for delivery. "
    "Please keep {amount} cash ready.",
    "delivered": "Freya: your order {number} was delivered. Thank you for shopping with us.",
}


async def text_status(payload: dict[str, Any]) -> None:
    """Tell the customer when a parcel is confirmed, handed over, on its way or delivered."""
    text = STATUS_SMS.get(payload["status"])
    if text is None or not payload.get("notify", True):
        return
    for parcel in payload["parcels"]:
        send_sms.delay(
            payload["phone"],
            text.format(
                number=parcel["number"],
                courier=parcel["courier_name"] or "the courier"
                if parcel["courier_name"]
                else "the courier",
                code=parcel["tracking_code"] or "not given yet",
                amount=parcel["cod_amount_display"],
                track=get_settings().site_link("/track"),
            ),
            f"order_{payload['status']}",
        )


async def rebuild_invoice(payload: dict[str, Any]) -> None:
    if payload["status"] in MONEY_MOVES:
        build_invoice_pdf.delay(payload["order_id"])


def register_event_handlers() -> None:
    events.subscribe(ORDER_PLACED, text_customer)
    events.subscribe(ORDER_PLACED, queue_invoice)
    events.subscribe(ORDER_CHANGED, text_status)
    events.subscribe(ORDER_CHANGED, rebuild_invoice)
