"""Development email provider: prints email to the log.

Phase: 1
"""

import logging

from app.core.config import get_settings
from app.integrations.email.base import EmailProvider

logger = logging.getLogger("freya.email.fake")


class FakeEmailProvider(EmailProvider):
    async def send(self, to: str, subject: str, html: str, text: str) -> None:
        if get_settings().ENV != "development":
            to, text = "[redacted]", "[redacted]"
        logger.info("fake email", extra={"to": to, "subject": subject, "text": text})
