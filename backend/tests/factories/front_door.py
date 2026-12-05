"""The way tests reach the admin: like the website's server does.

A test writes the route as it is declared (/api/v1/admin/me); this turns it into the private
address with the gate key, so every staff test goes through the real gate. A request with the
header X-Test-Direct is left exactly as written.

Phase: admin 3
"""

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import admin_address
from app.core.config import get_settings
from app.core.security import STAFF_COOKIE
from app.modules.admin.models import AdminAccess
from app.modules.admin.staff_dependencies import build_access_service

DIRECT = "X-Test-Direct"
KEY = "X-Freya-Gate-Key"
V = "/api/v1"


def cookie(http: httpx.AsyncClient, name: str) -> str | None:
    """A cookie by name. The staff cookies are kept once per private address, so
    http.cookies.get() would refuse to choose."""
    return next((c.value for c in reversed(list(http.cookies.jar)) if c.name == name), None)


async def names(session: AsyncSession) -> AdminAccess:
    return await build_access_service(session).row()


def key_headers() -> dict[str, str]:
    return {KEY: get_settings().admin_gate_key}


async def go_live(session: AsyncSession, monkeypatch: pytest.MonkeyPatch, env: str) -> None:
    """Act as a server that is not a development computer: it needs a random address and a
    gate key of its own, or the admin stays shut."""
    row = await names(session)
    row.admin_path = admin_address.new_path()
    await session.flush()
    monkeypatch.setattr(get_settings(), "ADMIN_GATE_KEY", "g" * 40)
    monkeypatch.setattr(get_settings(), "ENV", env)


async def private_path(session: AsyncSession, path: str, *, staff: bool) -> str | None:
    """The private form of a declared route, or None for a route that is not the admin's."""
    zone = path.startswith((f"{V}/admin/", f"{V}/pharmacy/"))
    door = path.startswith(f"{V}/staff/")
    shared = path in (f"{V}/uploads/image-url", f"{V}/uploads/confirm", "/health/deep", "/metrics")
    if not (zone or door or (shared and staff)):
        return None
    row = await names(session)
    if door:
        return f"/{row.admin_path}/gate/staff/{path.removeprefix(f'{V}/staff/')}"
    return f"/{row.api_prefix}/{path.removeprefix(f'{V}/').removeprefix('/')}"


def use_front_door(http: httpx.AsyncClient, session: AsyncSession) -> None:
    async def rewrite(request: httpx.Request) -> None:
        if DIRECT in request.headers:
            return
        staff = cookie(http, STAFF_COOKIE) is not None
        target = await private_path(session, request.url.path, staff=staff)
        if target is None:
            return
        request.url = request.url.copy_with(path=target)
        request.headers.update(key_headers())
        # which cookies go along depends on the address
        request.headers.pop("cookie", None)
        http.cookies.set_cookie_header(request)

    http.event_hooks["request"].insert(0, rewrite)
