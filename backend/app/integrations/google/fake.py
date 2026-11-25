"""Test double: tokens are looked up in a dict instead of being checked with Google.

Phase: 2
"""

from app.integrations.google.base import GoogleIdentity, GoogleVerifier, InvalidGoogleToken


class FakeGoogleVerifier(GoogleVerifier):
    def __init__(self, identities: dict[str, GoogleIdentity] | None = None) -> None:
        self.identities = identities or {}

    async def verify(self, id_token: str) -> GoogleIdentity:
        try:
            return self.identities[id_token]
        except KeyError as exc:
            raise InvalidGoogleToken from exc
