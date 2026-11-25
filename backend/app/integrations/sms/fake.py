"""Development SMS provider: prints SMS to the log.

Phase: 1
"""

import logging
from typing import ClassVar

from app.integrations.sms.base import SmsProvider

logger = logging.getLogger("freya.sms.fake")


class FakeSmsProvider(SmsProvider):
    # Every message "sent" in this process, so tests can read it.
    outbox: ClassVar[list[tuple[str, str]]] = []

    async def send(self, phone: str, text: str) -> None:
        self.outbox.append((phone, text))
        logger.info("fake sms", extra={"phone": phone, "text": text})
