"""The chosen Bangladesh SMS gateway.

Phase: 2
"""

from app.integrations.sms.base import SmsProvider


class GatewayBdSmsProvider(SmsProvider):
    async def send(self, phone: str, text: str) -> None:
        raise NotImplementedError("Phase 2")
