"""Amazon SES (or Postmark).

Phase: 4
"""

from app.integrations.email.base import EmailProvider


class SesEmailProvider(EmailProvider):
    async def send(self, to: str, subject: str, html: str, text: str) -> None:
        raise NotImplementedError("Phase 4")
