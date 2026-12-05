"""GoogleVerifier interface: verify(id_token) -> GoogleIdentity.

Phase: 2
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str | None
    email_verified: bool
    name: str | None


class InvalidGoogleToken(Exception):
    """The id_token is not signed by Google, is expired, or is for another app."""


class GoogleVerifier(ABC):
    @abstractmethod
    async def verify(self, id_token: str) -> GoogleIdentity:
        """Return who the token is for, or raise InvalidGoogleToken."""
