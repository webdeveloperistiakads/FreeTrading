"""Event handlers for sellers: text a shop after the database commit.

Phase: 5
"""

from typing import Any

from app.core import events
from app.modules.sellers.service import SHOP_SMS
from app.workers.publish import queue
from app.workers.tasks.sms import send_sms


async def text_shop(payload: dict[str, Any]) -> None:
    await queue(send_sms, payload["phone"], payload["text"], "shop_message")


def register_event_handlers() -> None:
    events.subscribe(SHOP_SMS, text_shop)
