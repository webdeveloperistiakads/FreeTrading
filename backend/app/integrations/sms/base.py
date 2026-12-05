"""SmsProvider interface: send(phone, text), and the errors it raises.

Phase: 2, 9
"""

from abc import ABC, abstractmethod


class SmsError(Exception):
    """A text was not confirmed as sent. The reason is safe to log and store: it never holds a
    key, a password, a phone number or the text of the message.

    maybe_sent: the request left this machine and no clear answer came back, so the provider may
    have sent it. Such a text is never sent again."""

    def __init__(self, reason: str, *, maybe_sent: bool = False) -> None:
        super().__init__(reason)
        self.reason = reason
        self.maybe_sent = maybe_sent


class SmsNetworkError(SmsError):
    """The provider was never reached, so trying again is safe."""


class SmsProvider(ABC):
    @abstractmethod
    async def send(self, phone: str, text: str, reference: str = "") -> str | None:
        """Send one SMS message and return the provider's id for it, if it gives one.

        phone is +8801XXXXXXXXX; reference is our own unique id for the message.
        Raises SmsNetworkError (safe to try again) or SmsError (not to be tried again)."""
