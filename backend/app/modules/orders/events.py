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

from app.core import events, metrics
from app.core.company import get_company
from app.core.config import get_settings
from app.integrations.sms.parts import sms_parts
from app.modules.orders.service import MONEY_MOVES, ORDER_CHANGED, ORDER_PAID, ORDER_PLACED
from app.workers.publish import queue
from app.workers.tasks.invoices import build_invoice_pdf
from app.workers.tasks.sms import send_sms

logger = logging.getLogger("freya.orders")

ORDER_SMS = "{company}: order {number} placed. Total {total}, cash on delivery. Track: {track}"


async def text_customer(payload: dict[str, Any]) -> None:
    company = get_company()
    text = ORDER_SMS.format(
        company=company.name,
        number=payload["number"],
        total=payload["total_display"],
        track=get_settings().site_link("/track"),
    )
    if company.COMPANY_HOTLINE:
        with_help = f"{text} Help: {company.COMPANY_HOTLINE}"
        if sms_parts(with_help) == 1:  # never pay for a second part for it
            text = with_help
    await queue(send_sms, payload["phone"], text, "order_placed")


PAID_SMS = "{company}: order {number} placed. {total} paid online. Track: {track}"
PAID_OUT_SMS = (
    "{company}: your order {number} is out for delivery. It is paid: give the rider no money."
)


async def text_paid(payload: dict[str, Any]) -> None:
    text = PAID_SMS.format(
        company=get_company().name,
        number=payload["number"],
        total=payload["total_display"],
        track=get_settings().site_link("/track"),
    )
    await queue(send_sms, payload["phone"], text, "order_paid")


async def queue_invoice(payload: dict[str, Any]) -> None:
    await queue(build_invoice_pdf, payload["order_id"])


STATUS_SMS = {
    "confirmed": "{company}: your order {number} is confirmed by the shop. Track: {track}",
    "handed_to_courier": "{company}: your order {number} is with {courier}, tracking code {code}. "
    "Track: {track}",
    "out_for_delivery": "{company}: your order {number} is out for delivery. "
    "Please keep {amount} cash ready.",
    "delivered": "{company}: your order {number} was delivered. Thank you for shopping with us.",
}


async def text_status(payload: dict[str, Any]) -> None:
    """Tell the customer when a parcel is confirmed, handed over, on its way or delivered."""
    text = STATUS_SMS.get(payload["status"])
    if text is None or not payload.get("notify", True):
        return
    if payload["status"] == "out_for_delivery" and payload.get("prepaid"):
        text = PAID_OUT_SMS
    for parcel in payload["parcels"]:
        await queue(
            send_sms,
            payload["phone"],
            text.format(
                company=get_company().name,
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
        await queue(build_invoice_pdf, payload["order_id"])


async def count_order(payload: dict[str, Any]) -> None:
    metrics.count(metrics.ORDERS)


def register_event_handlers() -> None:
    events.subscribe(ORDER_PLACED, count_order)
    events.subscribe(ORDER_PLACED, text_customer)
    events.subscribe(ORDER_PLACED, queue_invoice)
    events.subscribe(ORDER_PAID, text_paid)
    events.subscribe(ORDER_PAID, queue_invoice)
    events.subscribe(ORDER_CHANGED, text_status)
    events.subscribe(ORDER_CHANGED, rebuild_invoice)
