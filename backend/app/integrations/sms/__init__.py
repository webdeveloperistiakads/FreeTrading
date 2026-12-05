"""SMS gateways and the provider factory.

Phase: 2, 9
"""

from app.core.config import get_settings
from app.integrations.sms.base import SmsProvider
from app.integrations.sms.fake import FakeSmsProvider
from app.integrations.sms.http import HttpSmsProvider


def get_sms_provider(name: str | None = None) -> SmsProvider:
    """Pick the SMS provider by name, or from SMS_PROVIDER. "http" is the gateway of the SMS_*
    settings, "http_fallback" the one of SMS_FALLBACK_*."""
    settings = get_settings()
    chosen = name or settings.SMS_PROVIDER
    if chosen == "fake":
        return FakeSmsProvider()
    if chosen in ("http", "http_fallback"):
        return HttpSmsProvider(settings.sms_http(fallback=chosen == "http_fallback"))
    raise ValueError(f"unknown SMS provider: {chosen}")
