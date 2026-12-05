"""argon2 password hashing, OTP hashing, tokens, and the auth cookies.

Phase: 2, D (logins under load)

One password hash is tens of milliseconds of heavy work. Requests use the `_async` functions, which
run it in a few threads of their own: run in the request itself it stops the whole process, and
Redis calls then time out (logins answered 503). Scripts may use the plain functions.

Cookies (all SameSite=Lax):
  freya_access   httpOnly, path /, 15 minutes, a signed JWT.
  freya_refresh  httpOnly, path /api/v1/auth, 30 days (or until the browser closes), opaque.
  freya_csrf     readable by JavaScript, path /. The site copies it into the X-CSRF-Token header.
  freya_staff    staff only: httpOnly, SameSite=Strict, host only, only the two private admin
                 addresses (never a shop page), opaque (the session is kept in the database).
  freya_staff_csrf  the same two addresses, SameSite=Strict, readable by the staff pages.
"""

import asyncio
import hashlib
import hmac
import secrets
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Request, Response

from app.core.config import get_settings

ACCESS_COOKIE = "freya_access"
REFRESH_COOKIE = "freya_refresh"
CSRF_COOKIE = "freya_csrf"
REFRESH_COOKIE_PATH = "/api/v1/auth"
CSRF_HEADER = "X-CSRF-Token"
# The staff cookies go only to the private admin addresses (app/api/admin_gate.py).
STAFF_COOKIE = "freya_staff"
# Their own, so that a customer login ending in the same browser leaves the staff session whole.
STAFF_CSRF_COOKIE = "freya_staff_csrf"

TokenType = Literal["access", "signup"]
_ALGORITHM = "HS256"

# argon2id with the OWASP minimum settings (19 MiB, 2 passes).
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
# Per process. More hardly hashes faster (memory is the limit, and there are several processes),
# takes 19 MiB each, and leaves less processor for everything else.
HASH_THREADS = 2
_hash_threads = ThreadPoolExecutor(HASH_THREADS, thread_name_prefix="argon2")


class TokenError(Exception):
    """The token is missing, malformed, wrongly signed, or the wrong kind."""


class TokenExpired(TokenError):
    """The token was fine but is past its expiry."""


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, password)
    except (VerificationError, InvalidHashError):
        return False


async def _in_hash_thread[T](work: Callable[[], T]) -> T:
    return await asyncio.get_running_loop().run_in_executor(_hash_threads, work)


async def hash_password_async(password: str) -> str:
    return await _in_hash_thread(lambda: hash_password(password))


async def verify_password_async(password: str, hashed: str) -> bool:
    return await _in_hash_thread(lambda: verify_password(password, hashed))


def hash_otp(code: str, *, phone: str, purpose: str) -> str:
    """HMAC-SHA256 of the code, bound to the phone and purpose."""
    key = get_settings().JWT_SECRET.encode()
    return hmac.new(key, f"{purpose}:{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def otp_matches(code: str, expected_hash: str, *, phone: str, purpose: str) -> bool:
    return hmac.compare_digest(hash_otp(code, phone=phone, purpose=purpose), expected_hash)


def generate_otp() -> str:
    """A random six digit code. DEV_FIXED_OTP (development only) forces a known one."""
    settings = get_settings()
    # the settings refuse the fixed code outside development; this is the second lock
    fixed = settings.DEV_FIXED_OTP if settings.ENV == "development" else ""
    return fixed or f"{secrets.randbelow(1_000_000):06d}"


def new_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    """Refresh tokens are stored hashed, so a database leak does not leak sessions."""
    return hashlib.sha256(token.encode()).hexdigest()


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def _encode(
    subject: str, token_type: TokenType, lifetime: timedelta, claims: dict[str, Any]
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        **claims,
        "sub": subject,
        "typ": token_type,
        "iat": now,
        "exp": now + lifetime,
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, get_settings().JWT_SECRET, algorithm=_ALGORITHM)


def create_access_token(subject: str, claims: dict[str, Any] | None = None) -> str:
    minutes = get_settings().ACCESS_TOKEN_MINUTES
    return _encode(subject, "access", timedelta(minutes=minutes), claims or {})


def create_signup_token(phone: str, minutes: int = 10) -> str:
    return _encode(phone, "signup", timedelta(minutes=minutes), {})


def decode_token(token: str, expected: TokenType) -> dict[str, Any]:
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            get_settings().JWT_SECRET,
            algorithms=[_ALGORITHM],
            options={"require": ["exp", "sub", "typ", "jti"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpired("token expired") from exc
    except jwt.PyJWTError as exc:
        raise TokenError("invalid token") from exc
    if payload.get("typ") != expected:
        raise TokenError("wrong token type")
    return payload


def _cookie_domain() -> str | None:
    """localhost (and empty) means a host-only cookie: browsers reject Domain=localhost."""
    domain = get_settings().COOKIE_DOMAIN.strip()
    return None if domain in ("", "localhost") else domain


def _set_cookie(
    response: Response,
    key: str,
    value: str,
    *,
    path: str,
    http_only: bool,
    max_age: int | None,
) -> None:
    response.set_cookie(
        key,
        value,
        max_age=max_age,
        path=path,
        domain=_cookie_domain(),
        secure=get_settings().COOKIE_SECURE,
        httponly=http_only,
        samesite="lax",
    )


def set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
    *,
    remember_me: bool = True,
) -> None:
    """Set all three cookies. With remember_me off, refresh and csrf end with the browser."""
    settings = get_settings()
    persistent = settings.REFRESH_TOKEN_DAYS * 24 * 3600 if remember_me else None
    _set_cookie(
        response,
        ACCESS_COOKIE,
        access_token,
        path="/",
        http_only=True,
        max_age=settings.ACCESS_TOKEN_MINUTES * 60,
    )
    _set_cookie(
        response,
        REFRESH_COOKIE,
        refresh_token,
        path=REFRESH_COOKIE_PATH,
        http_only=True,
        max_age=persistent,
    )
    _set_cookie(response, CSRF_COOKIE, csrf_token, path="/", http_only=False, max_age=persistent)


def set_csrf_cookie(response: Response, csrf_token: str, *, remember_me: bool = True) -> None:
    persistent = get_settings().REFRESH_TOKEN_DAYS * 24 * 3600 if remember_me else None
    _set_cookie(response, CSRF_COOKIE, csrf_token, path="/", http_only=False, max_age=persistent)


def staff_cookie_paths(request: Request) -> tuple[str, str]:
    """Where this browser keeps the staff cookies: (the private page address, the private API
    address). Put there by the admin gate, without which no staff route is reached."""
    paths: tuple[str, str] = request.state.admin_cookie_paths
    return paths


def _set_staff(
    response: Response, key: str, value: str, paths: tuple[str, str], *, http_only: bool
) -> None:
    """Host only (never COOKIE_DOMAIN), SameSite=Strict; ends with the browser, and on the
    server much sooner."""
    for path in paths:
        response.set_cookie(
            key,
            value,
            path=path,
            secure=get_settings().COOKIE_SECURE,
            httponly=http_only,
            samesite="strict",
        )


def set_staff_cookie(response: Response, token: str, paths: tuple[str, str]) -> None:
    _set_staff(response, STAFF_COOKIE, token, paths, http_only=True)


def set_staff_csrf_cookie(response: Response, token: str, paths: tuple[str, str]) -> None:
    """Readable by the page, which sends it back in the X-CSRF-Token header."""
    _set_staff(response, STAFF_CSRF_COOKIE, token, paths, http_only=False)


def clear_staff_cookie(response: Response, paths: tuple[str, str]) -> None:
    for path in paths:
        response.delete_cookie(STAFF_COOKIE, path=path)
        response.delete_cookie(STAFF_CSRF_COOKIE, path=path)


def clear_auth_cookies(response: Response) -> None:
    for key, path in (
        (ACCESS_COOKIE, "/"),
        (REFRESH_COOKIE, REFRESH_COOKIE_PATH),
        (CSRF_COOKIE, "/"),
    ):
        response.delete_cookie(key, path=path, domain=_cookie_domain())
