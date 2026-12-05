"""Event handlers for support: send the staff reply by SMS or email, after the commit.

Phase: 7
"""

from typing import Any

from app.core import events
from app.modules.support.service import TICKET_ANSWERED
from app.workers.publish import queue
from app.workers.tasks.email import send_email
from app.workers.tasks.sms import send_sms


async def send_answer(payload: dict[str, Any]) -> None:
    if payload["channel"] == "email":
        await queue(send_email, payload["to"], payload["subject"], payload["text"])
    else:
        await queue(send_sms, payload["to"], payload["text"], "support_reply")


def register_event_handlers() -> None:
    events.subscribe(TICKET_ANSWERED, send_answer)
