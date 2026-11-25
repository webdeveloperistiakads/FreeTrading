"""SMS gateways and the provider factory.

Phase: 1
"""

from app.core.config import get_settings
from app.integrations.sms.base import SmsProvider
from app.integrations.sms.fake import FakeSmsProvider
from app.integrations.sms.gateway_bd import GatewayBdSmsProvider


def get_sms_provider() -> SmsProvider:
    """Pick the SMS provider from SMS_PROVIDER (fake or gateway_bd)."""
    if get_settings().SMS_PROVIDER == "gateway_bd":
        return GatewayBdSmsProvider()
    return FakeSmsProvider()
