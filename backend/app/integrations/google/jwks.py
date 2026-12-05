"""The real check: verify the RS256 signature with Google's published public keys.

Phase: 2
"""

import time
from typing import Any

import httpx
import jwt

from app.core.config import get_settings
from app.integrations.google.base import GoogleIdentity, GoogleVerifier, InvalidGoogleToken

CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ["accounts.google.com", "https://accounts.google.com"]
_KEYS_TTL_SECONDS = 3600

_cache: dict[str, Any] = {"keys": None, "fetched": 0.0}


async def _public_keys() -> jwt.PyJWKSet:
    if _cache["keys"] is None or time.time() - _cache["fetched"] > _KEYS_TTL_SECONDS:
        async with httpx.AsyncClient(timeout=5) as http:
            response = await http.get(CERTS_URL)
            response.raise_for_status()
        _cache["keys"] = jwt.PyJWKSet.from_dict(response.json())
        _cache["fetched"] = time.time()
    keys: jwt.PyJWKSet = _cache["keys"]
    return keys


class JwksGoogleVerifier(GoogleVerifier):
    async def verify(self, id_token: str) -> GoogleIdentity:
        client_id = get_settings().GOOGLE_CLIENT_ID
        if not client_id:
            raise InvalidGoogleToken
        try:
            kid = jwt.get_unverified_header(id_token).get("kid")
            keys = await _public_keys()
            key = next((k for k in keys.keys if k.key_id == kid), None)
            if key is None:
                raise InvalidGoogleToken
            claims = jwt.decode(
                id_token,
                key.key,
                algorithms=["RS256"],
                audience=client_id,
                issuer=ISSUERS,
                options={"require": ["exp", "sub", "aud", "iss"]},
            )
        except (jwt.PyJWTError, httpx.HTTPError) as exc:
            raise InvalidGoogleToken from exc
        return GoogleIdentity(
            sub=str(claims["sub"]),
            email=claims.get("email"),
            email_verified=bool(claims.get("email_verified")),
            name=claims.get("name"),
        )
