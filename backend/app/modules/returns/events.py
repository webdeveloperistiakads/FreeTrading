"""Event handlers for returns.

Phase: 7

return_pickup_requested   queue the reverse courier booking
return_changed            text the customer
"""

import uuid
from typing import Any

from app.core import events
from app.modules.returns.requests_service import PICKUP_REQUESTED
from app.modules.returns.service import RETURN_CHANGED
from app.workers.publish import queue
from app.workers.tasks.returns import book_pickup, text_return


async def queue_pickup(payload: dict[str, Any]) -> None:
    await queue(book_pickup, str(uuid.UUID(payload["return_id"])))


async def queue_text(payload: dict[str, Any]) -> None:
    await queue(text_return, payload["return_id"])


def register_event_handlers() -> None:
    events.subscribe(PICKUP_REQUESTED, queue_pickup)
    events.subscribe(RETURN_CHANGED, queue_text)
