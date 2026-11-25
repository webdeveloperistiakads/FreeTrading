"""SmsProvider interface: send(phone, text).

Phase: 2
"""

from abc import ABC, abstractmethod


class SmsProvider(ABC):
    @abstractmethod
    async def send(self, phone: str, text: str) -> None:
        """Send one SMS message."""
