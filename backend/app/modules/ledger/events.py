"""Event handlers for ledger.

Phase: 6

parcel_delivered: queue the writing of the shop's ledger entries. If the task is lost, the weekly
payout run and the daily job find the parcel and write them.
"""

from typing import Any

from app.core import events
from app.modules.orders.service import PARCEL_DELIVERED
from app.workers.publish import queue
from app.workers.tasks.payouts import record_delivery


async def queue_entries(payload: dict[str, Any]) -> None:
    await queue(record_delivery, payload["seller_order_id"])


def register_event_handlers() -> None:
    events.subscribe(PARCEL_DELIVERED, queue_entries)
