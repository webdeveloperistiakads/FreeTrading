"""Development SMS provider: prints SMS to the log.

Phase: 1
"""

import logging
from typing import ClassVar

from app.core.config import get_settings
from app.integrations.sms.base import SmsProvider

logger = logging.getLogger("freya.sms.fake")


class FakeSmsProvider(SmsProvider):
    # Every message "sent" in this process, so tests can read it.
    outbox: ClassVar[list[tuple[str, str]]] = []

    async def send(self, phone: str, text: str, reference: str = "") -> str | None:
        self.outbox.append((phone, text))
        # the text carries login codes: readable on a developer's machine only
        shown = text if get_settings().ENV == "development" else "[redacted]"
        logger.info("fake sms", extra={"phone": phone, "text": shown})
        return f"fake-{reference}" if reference else None
