"""Event handlers for webhooks: process a saved message after the commit.

Phase: 5
"""

from typing import Any

from app.core import events
from app.modules.webhooks.service import WEBHOOK_RECEIVED
from app.workers.publish import queue
from app.workers.tasks.couriers import process_webhook


async def queue_processing(payload: dict[str, Any]) -> None:
    await queue(process_webhook, payload["inbox_id"])


def register_event_handlers() -> None:
    events.subscribe(WEBHOOK_RECEIVED, queue_processing)
