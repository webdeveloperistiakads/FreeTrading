"""Event handlers for shipping.

Phase: 5

shipment_requested          queue the courier booking
order_changed (cancelled)   withdraw the parcel's booking
"""

from typing import Any

from app.core import events
from app.modules.orders.service import ORDER_CHANGED
from app.modules.shipping.service import SHIPMENT_REQUESTED
from app.workers.publish import queue
from app.workers.tasks.couriers import book_pickup, cancel_booking


async def queue_booking(payload: dict[str, Any]) -> None:
    await queue(book_pickup, payload["shipment_id"])


async def withdraw_bookings(payload: dict[str, Any]) -> None:
    if payload["status"] == "cancelled":
        for parcel in payload["parcels"]:
            await queue(cancel_booking, parcel["seller_order_id"])


def register_event_handlers() -> None:
    events.subscribe(SHIPMENT_REQUESTED, queue_booking)
    events.subscribe(ORDER_CHANGED, withdraw_bookings)
