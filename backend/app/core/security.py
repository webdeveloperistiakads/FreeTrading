"""argon2 hashing, OTP hashing, token create and verify, cookies.

Phase: 2
"""

from typing import Any

from fastapi import Response


def hash_password(password: str) -> str:
    raise NotImplementedError("Phase 2")


def verify_password(password: str, hashed: str) -> bool:
    raise NotImplementedError("Phase 2")


def hash_otp(code: str) -> str:
    raise NotImplementedError("Phase 2")


def create_access_token(subject: str, claims: dict[str, Any] | None = None) -> str:
    raise NotImplementedError("Phase 2")


def create_refresh_token(subject: str) -> str:
    raise NotImplementedError("Phase 2")


def decode_token(token: str) -> dict[str, Any]:
    raise NotImplementedError("Phase 2")


def set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    raise NotImplementedError("Phase 2")
