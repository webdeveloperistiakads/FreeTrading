"""Development SMS provider: prints SMS to the log.

Phase: 1
"""

import logging

from app.integrations.sms.base import SmsProvider

logger = logging.getLogger("freya.sms.fake")


class FakeSmsProvider(SmsProvider):
    async def send(self, phone: str, text: str) -> None:
        logger.info("fake sms", extra={"phone": phone, "text": text})
