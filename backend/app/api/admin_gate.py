"""The only way into the admin API, and it looks like nothing from outside.

Phase: admin 3

The staff routes are declared under /api/v1/admin, /api/v1/staff and /api/v1/pharmacy, and no
visitor can ask for those: they answer like any unknown address. The website's own server (it
proves itself with ADMIN_GATE_KEY) asks for the private forms instead, with the addresses the
browser used:

  /<admin_path>/gate/staff/...   the sign-in and invite endpoints: no session needed
  /<api_prefix>/admin/...        everything else: only with a full, live staff session
  (also /<api_prefix>/pharmacy, /uploads/image-url, /uploads/confirm, /health/deep, /metrics)

Nothing is ever refused here. A request that may not pass is sent on to an address that does not
exist, so the answer is built by the very code that answers every unknown address.

Two addresses of its own tell the website's server what it needs: /internal/gate/config (the two
names) and /internal/gate/check (does this visitor get in?). Without the key they do not exist.
"""

import hmac
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import cookie_parser
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core import admin_address
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import STAFF_COOKIE
from app.modules.admin.models import AdminAccess
from app.modules.admin.staff_dependencies import build_access_service, build_staff_auth_service

logger = logging.getLogger("freya.admin_gate")

KEY_HEADER = "x-freya-gate-key"
SEGMENT_HEADER = "x-freya-gate-segment"
CONFIG = "/internal/gate/config"
CHECK = "/internal/gate/check"
NOWHERE = "/api/v1/_missing"
STAFF_ONLY = ("/api/v1/admin", "/api/v1/staff", "/api/v1/pharmacy")
DOOR = "gate/staff/"
# what may be asked for without a session
DOOR_ROUTES = frozenset(
    {
        ("POST", "auth/sign-in"),
        ("POST", "auth/code"),
        ("POST", "auth/enrol/start"),
        ("POST", "auth/enrol/confirm"),
        ("POST", "auth/sign-out"),
        ("GET", "invite/check"),
        ("POST", "invite/accept"),
        ("GET", "invite/page"),
    }
)
ZONE_TREES = ("admin/", "pharmacy/")
ZONE_SINGLE = {
    "uploads/image-url": "/api/v1/uploads/image-url",
    "uploads/confirm": "/api/v1/uploads/confirm",
    "health/deep": "/health/deep",
    "metrics": "/metrics",
}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
API_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "X-Robots-Tag": "noindex, nofollow",
}


@dataclass(frozen=True)
class Passage:
    target: str
    address: str | None
    cookie_paths: tuple[str, str]


def _under(path: str, base: str) -> bool:
    return path == base or path.startswith(f"{base}/")


def _keyed(headers: Headers) -> bool:
    expected = get_settings().admin_gate_key
    given = headers.get(KEY_HEADER, "")
    return bool(expected) and hmac.compare_digest(given.encode(), expected.encode())


def _address(scope: Scope, headers: Headers) -> str | None:
    settings = get_settings()
    client = scope.get("client")
    return admin_address.visitor_address(
        headers.getlist(settings.TRUSTED_PROXY_HEADER),
        settings.TRUSTED_PROXY_COUNT,
        client[0] if client else None,
    )


def _foreign(method: str, headers: Headers) -> bool:
    """A change asked for by a page of another site."""
    if method in SAFE_METHODS:
        return False
    if headers.get("sec-fetch-site") == "cross-site":
        return True
    origin = headers.get("origin")
    if origin is None:
        return False  # not a browser's cross site request; the CSRF token is still checked
    settings = get_settings()
    own = {
        f"{parts.scheme}://{parts.netloc}"
        for parts in map(urlsplit, (settings.FRONTEND_URL, settings.SITE_URL))
    }
    return origin not in own


@asynccontextmanager
async def _database(scope: Scope) -> Any:
    """The same session a route would get (and a test's replacement of it)."""
    provider = scope["app"].dependency_overrides.get(get_db, get_db)
    async with asynccontextmanager(provider)() as session:
        yield session


async def _signed_in(session: Any, headers: Headers) -> bool:
    token = cookie_parser(headers.get("cookie", "")).get(STAFF_COOKIE)
    if not token:
        return False
    try:
        row, _ = await build_staff_auth_service(session).resolve(token)
    except AppError:
        return False
    return bool(row.kind == "full")


def _paths(row: AdminAccess) -> tuple[str, str]:
    """Where the staff cookies go, as the browser sees it."""
    return f"/{row.admin_path}", f"/{row.api_prefix}"


class AdminGateMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        path: str = scope["path"]
        if any(_under(path, base) for base in STAFF_ONLY):
            self._move(scope, NOWHERE)
        elif _keyed(headers):
            if path in (CONFIG, CHECK) and scope["method"] == "GET":
                answer = JSONResponse(
                    await self._answer(scope, headers, path), headers={"Cache-Control": "no-store"}
                )
                await answer(scope, receive, send)
                return
            try:
                passage = await self._decide(scope, headers, path)
            except Exception:  # whatever broke, a stranger sees a missing page
                logger.exception("the admin gate could not decide")
                self._move(scope, NOWHERE)
            else:
                if isinstance(passage, Passage):
                    await self._through(passage, scope, receive, send)
                    return
                if passage is False:
                    self._move(scope, NOWHERE)
        await self.app(scope, receive, send)

    @staticmethod
    def _move(scope: Scope, target: str) -> None:
        """Changed in place, so that no log line holds the private address either."""
        scope["path"] = target
        scope["raw_path"] = target.encode()

    async def _answer(self, scope: Scope, headers: Headers, path: str) -> dict[str, Any]:
        async with _database(scope) as session:
            access = build_access_service(session)
            row = await access.row()
            ready = access.open_for_business(row)
            if path == CONFIG:
                return {
                    "path": row.admin_path if ready else None,
                    "api": row.api_prefix if ready else None,
                }
            current = (
                ready
                and headers.get(SEGMENT_HEADER, "") in (row.admin_path, row.api_prefix)
                and await access.admits(row, _address(scope, headers))
            )
            signed_in = current and await _signed_in(session, headers)
            return {
                "current": current,
                "signed_in": signed_in,
                "api": row.api_prefix if current else None,
            }

    async def _decide(self, scope: Scope, headers: Headers, path: str) -> Passage | bool | None:
        """A Passage: let in. False: a private address, but not for this request. None: an
        address that is nothing to do with the admin."""
        first, _, rest = path.removeprefix("/").partition("/")
        method: str = scope["method"]
        async with _database(scope) as session:
            access = build_access_service(session)
            row = await access.row()
            if first not in (row.admin_path, row.api_prefix):
                return None
            if not access.open_for_business(row) or _foreign(method, headers):
                return False
            address = _address(scope, headers)
            if not await access.admits(row, address):
                return False
            if first == row.admin_path:
                route = rest.removeprefix(DOOR)
                if not rest.startswith(DOOR) or (method, route) not in DOOR_ROUTES:
                    return False
                return Passage(f"/api/v1/staff/{route}", address, _paths(row))
            if rest.startswith(ZONE_TREES):
                target = f"/api/v1/{rest}"
            elif rest in ZONE_SINGLE:
                target = ZONE_SINGLE[rest]
            else:
                return False
            if not await _signed_in(session, headers):
                return False
            return Passage(target, address, _paths(row))

    async def _through(self, passage: Passage, scope: Scope, receive: Receive, send: Send) -> None:
        self._move(scope, passage.target)
        # from here on the caller is the address worked out above, and nothing a header says
        scope["client"] = (passage.address or "unknown", 0)
        dropped = {b"x-forwarded-for", KEY_HEADER.encode()}
        scope["headers"] = [(k, v) for k, v in scope["headers"] if k.lower() not in dropped]
        state: dict[str, Any] = scope.setdefault("state", {})
        state["admin_cookie_paths"] = passage.cookie_paths

        async def guarded(message: Message) -> None:
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                # the admin is for its own origin: no other site is told it may read this
                for name in [n for n in out.keys() if n.startswith("access-control-")]:
                    del out[name]
                for name, value in API_HEADERS.items():
                    if name == "Cache-Control" and "no-store" in out.get(name, ""):
                        continue
                    out[name] = value
                if "admin_csp" in state:
                    out["Content-Security-Policy"] = state["admin_csp"]
            await send(message)

        await self.app(scope, receive, guarded)
