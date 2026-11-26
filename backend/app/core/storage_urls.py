"""Public image URLs and signed (time limited) upload links.

Phase: 3

Public images live under CDN_BASE_URL (the site's own address when it is empty, so the files in the
frontend's public/images folder work in development). Private files are only ever reached through
links that expire after SIGNED_URL_SECONDS (5 minutes).
"""

import hashlib
import hmac
import time
from urllib.parse import quote

from app.core.config import get_settings


def public_url(key: str | None) -> str | None:
    """The browser URL for a stored public image key (for example images/products/kettle-1.jpg)."""
    if not key:
        return None
    if key.startswith(("http://", "https://")):
        return key
    base = get_settings().CDN_BASE_URL.rstrip("/") or get_settings().FRONTEND_URL.rstrip("/")
    return f"{base}/{key.lstrip('/')}"


def _sign(key: str, content_type: str, expires: int) -> str:
    secret = get_settings().JWT_SECRET.encode()
    return hmac.new(
        secret, f"put|{key}|{content_type}|{expires}".encode(), hashlib.sha256
    ).hexdigest()


def sign_local_upload(key: str, content_type: str, expires_seconds: int) -> str:
    """Development only: a signed link to the API's own upload endpoint."""
    expires = int(time.time()) + expires_seconds
    sig = _sign(key, content_type, expires)
    base = get_settings().API_BASE_URL.rstrip("/")
    return f"{base}/api/v1/uploads/dev-put/{quote(key)}?type={quote(content_type)}&expires={expires}&sig={sig}"


def verify_local_upload(key: str, content_type: str, expires: int, sig: str) -> bool:
    if expires < time.time():
        return False
    return hmac.compare_digest(_sign(key, content_type, expires), sig)


def signed_upload_url(key: str, content_type: str, expires_seconds: int | None = None) -> str:
    return sign_local_upload(
        key, content_type, expires_seconds or get_settings().SIGNED_URL_SECONDS
    )


def _sign_download(key: str, filename: str, expires: int) -> str:
    secret = get_settings().JWT_SECRET.encode()
    return hmac.new(secret, f"get|{key}|{filename}|{expires}".encode(), hashlib.sha256).hexdigest()


def sign_local_download(key: str, filename: str, expires_seconds: int) -> str:
    """Development only: a signed link to the API's own download endpoint."""
    expires = int(time.time()) + expires_seconds
    sig = _sign_download(key, filename, expires)
    base = get_settings().API_BASE_URL.rstrip("/")
    return (
        f"{base}/api/v1/uploads/dev-get/{quote(key)}"
        f"?name={quote(filename)}&expires={expires}&sig={sig}"
    )


def verify_local_download(key: str, filename: str, expires: int, sig: str) -> bool:
    if expires < time.time():
        return False
    return hmac.compare_digest(_sign_download(key, filename, expires), sig)
