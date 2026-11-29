"""Event handlers for auth: text the one time code.

Phase: 2

The service publishes "auth.otp_requested" during the request; core/events.py holds it until the
database commit succeeded, then this handler queues the Celery task. The SMS is never sent by the
request itself.
"""

from typing import Any

from app.core import events
from app.core.company import get_company
from app.modules.auth.service import OTP_EVENT
from app.workers.publish import queue
from app.workers.tasks.sms import send_sms

OTP_SMS = "Your {company} code is {code}. It expires in 5 minutes. Never share it."


async def on_otp_requested(payload: dict[str, Any]) -> None:
    await queue(
        send_sms,
        payload["phone"],
        OTP_SMS.format(company=get_company().name, code=payload["code"]),
        f"otp_{payload['purpose']}",
        keep=False,
    )


def register_event_handlers() -> None:
    events.subscribe(OTP_EVENT, on_otp_requested)
