"""Google sign in: check an id_token against Google's public keys.

Phase: 2
"""

from app.integrations.google.base import GoogleIdentity, GoogleVerifier
from app.integrations.google.fake import FakeGoogleVerifier
from app.integrations.google.jwks import JwksGoogleVerifier


def get_google_verifier() -> GoogleVerifier:
    return JwksGoogleVerifier()


__all__ = ["FakeGoogleVerifier", "GoogleIdentity", "GoogleVerifier", "get_google_verifier"]
