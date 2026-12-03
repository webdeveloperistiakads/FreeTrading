"""Authenticator app codes (TOTP, RFC 6238: SHA-1, 6 digits, 30 seconds) and keeping the secrets.

Phase: admin 2

A secret is stored only encrypted, with a key made from STAFF_SECRET_KEY. Recovery codes and other
one time values are stored only as keyed hashes.
"""

import base64
import hashlib
import hmac
import secrets
import struct
from datetime import datetime
from urllib.parse import quote

from cryptography.fernet import Fernet

from app.core.config import get_settings

PERIOD = 30
DIGITS = 6
WINDOW = 1  # one step before and after, for a clock that is a little off
ISSUER = "Freya Trading"
RECOVERY_CODES = 10
_RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no i, l, o, 0, 1


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def step_of(moment: datetime) -> int:
    return int(moment.timestamp()) // PERIOD


def code_at(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 10**DIGITS:0{DIGITS}d}"


def matching_step(secret: str, code: str, moment: datetime, last_used: int | None) -> int | None:
    """The time step this code belongs to, or None. A step already used (or older than it) is
    refused, so a code works once."""
    typed = code.strip().replace(" ", "")
    if len(typed) != DIGITS or not typed.isascii() or not typed.isdigit():
        return None
    now = step_of(moment)
    for step in range(now - WINDOW, now + WINDOW + 1):
        if hmac.compare_digest(code_at(secret, step), typed):
            return None if last_used is not None and step <= last_used else step
    return None


def otpauth_uri(secret: str, account: str) -> str:
    label = quote(f"{ISSUER}:{account[:40]}", safe=":@")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(ISSUER)}"


def _key(purpose: str) -> bytes:
    return hmac.new(get_settings().staff_secret_key.encode(), purpose.encode(), "sha256").digest()


def encrypt_secret(secret: str) -> str:
    return Fernet(base64.urlsafe_b64encode(_key("totp"))).encrypt(secret.encode()).decode()


def decrypt_secret(stored: str) -> str:
    return Fernet(base64.urlsafe_b64encode(_key("totp"))).decrypt(stored.encode()).decode()


def keyed_hash(purpose: str, value: str) -> str:
    """For short one time values (recovery codes, the ownership code): useless without the key."""
    return hmac.new(_key(purpose), value.encode(), "sha256").hexdigest()


def new_recovery_codes() -> list[str]:
    def group() -> str:
        return "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(5))

    return [f"{group()}-{group()}" for _ in range(RECOVERY_CODES)]


def recovery_hash(code: str) -> str:
    return keyed_hash("recovery", "".join(code.lower().split()).replace("-", ""))
