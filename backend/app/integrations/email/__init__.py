"""Email sending and the provider factory.

Phase: 1
"""

from app.core.config import get_settings
from app.integrations.email.base import EmailProvider
from app.integrations.email.fake import FakeEmailProvider
from app.integrations.email.ses import SesEmailProvider


def get_email_provider() -> EmailProvider:
    """Pick the email provider from EMAIL_PROVIDER (fake or ses)."""
    if get_settings().EMAIL_PROVIDER == "ses":
        return SesEmailProvider()
    return FakeEmailProvider()
