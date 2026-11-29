"""Event handlers for pharmacy: tell the customer the decision, after the commit.

Phase: 7
"""

from typing import Any

from app.core import events
from app.modules.pharmacy.service import PRESCRIPTION_DECIDED
from app.workers.publish import queue
from app.workers.tasks.sms import send_sms


async def text_customer(payload: dict[str, Any]) -> None:
    await queue(send_sms, payload["phone"], payload["text"], "prescription")


def register_event_handlers() -> None:
    events.subscribe(PRESCRIPTION_DECIDED, text_customer)
