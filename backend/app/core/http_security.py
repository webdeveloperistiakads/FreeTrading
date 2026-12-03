"""Security headers and CSRF (double submit cookie) as plain ASGI middleware.

Phase: 2

CSRF: a request that changes data (not GET, HEAD, OPTIONS) and carries a login cookie must send the
same value in the X-CSRF-Token header as in the freya_csrf cookie
(freya_staff_csrf where the staff cookie goes). Requests with no login cookie
(login, sign up, OTP) and provider callbacks under /api/v1/webhooks are not affected: they have
nothing for another site to hijack. CSRF_ENABLED=false turns the check off (tests of other things).
"""

import hmac
from http.cookies import SimpleCookie

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings
from app.core.errors import error_response
from app.core.security import (
    ACCESS_COOKIE,
    CSRF_COOKIE,
    CSRF_HEADER,
    REFRESH_COOKIE,
    STAFF_COOKIE,
    STAFF_CSRF_COOKIE,
)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# Webhooks and signed upload links carry their own proof (a signature), not a login cookie.
EXEMPT_PREFIXES = ("/api/v1/webhooks", "/api/v1/uploads/dev-put")


def _cookies(headers: Headers) -> dict[str, str]:
    jar: SimpleCookie = SimpleCookie()
    jar.load(headers.get("cookie", ""))
    return {key: morsel.value for key, morsel in jar.items()}


class SecurityHeadersMiddleware:
    """HSTS (when cookies are Secure), nosniff, referrer policy, and no framing."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        hsts = get_settings().COOKIE_SECURE

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
                headers["Content-Security-Policy"] = "frame-ancestors 'none'"
                headers["X-Frame-Options"] = "DENY"
                if hsts:
                    headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            await send(message)

        await self.app(scope, receive, send_with_headers)


class CsrfMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not get_settings().CSRF_ENABLED:
            await self.app(scope, receive, send)
            return
        if scope["method"] in SAFE_METHODS or scope["path"].startswith(EXEMPT_PREFIXES):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        cookies = _cookies(headers)
        if any(name in cookies for name in (ACCESS_COOKIE, REFRESH_COOKIE, STAFF_COOKIE)):
            staff = STAFF_COOKIE in cookies  # sent to the staff addresses only
            cookie = cookies.get(STAFF_CSRF_COOKIE if staff else CSRF_COOKIE, "")
            header = headers.get(CSRF_HEADER, "")
            if not cookie or not hmac.compare_digest(cookie, header):
                response = error_response(
                    Request(scope),
                    403,
                    "csrf_failed",
                    "Your session could not be checked. Refresh the page and try again.",
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
