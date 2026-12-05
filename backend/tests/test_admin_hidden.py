"""Admin phase 3: without a staff session the admin is not there. Every private address answers
exactly like an address that never existed.

Phase: admin 3
"""

import json
import logging
import statistics
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import admin_address
from app.core.config import get_settings
from app.core.permissions import Role
from app.integrations.sms.fake import FakeSmsProvider
from app.main import create_app
from app.modules.admin.staff_dependencies import build_access_service
from tests.factories.front_door import DIRECT, cookie, go_live, key_headers, names
from tests.factories.staff import staff_sign_in
from tests.factories.staff_flow import A, S, at, code, password_step, person

V = "/api/v1"
OLD_ADDRESSES = (
    "/admin",
    "/admin/login",
    "/staff-desk/login",
    "/login-admin",
    "/wp-admin",
    f"{V}/admin",
    f"{V}/admin/me",
    f"{V}/admin/me/",
    f"{V}/admin/orders",
    f"{V}/pharmacy/prescriptions",
    f"{V}/staff/auth/sign-in",
    f"{V}/staff/invite/page",
)
METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
__all__ = ["at"]


@pytest_asyncio.fixture(loop_scope="session")
async def raw(db_client: httpx.AsyncClient) -> AsyncIterator[httpx.AsyncClient]:
    """Asks for exactly the address written: no gate key, no rewriting."""
    http = httpx.AsyncClient(transport=db_client._transport, base_url="http://test")  # noqa: SLF001
    yield http
    await http.aclose()


def picture(r: httpx.Response) -> tuple[int, Any, dict[str, str]]:
    """Everything a visitor can see, without the number each request gets."""
    body: Any = r.content
    if r.content:
        body = json.loads(r.content)
        body.get("error", {}).pop("request_id", None)
    headers = {k: v for k, v in r.headers.items() if k != "x-request-id"}
    return r.status_code, body, headers


async def private_addresses(session: AsyncSession) -> list[str]:
    row = await names(session)
    page, api = f"/{row.admin_path}", f"/{row.api_prefix}"
    return [
        page,
        f"{page}/orders",
        f"{page}/gate",
        f"{page}/gate/staff/nothing",
        api,
        f"{api}/admin/me",
        f"{api}/admin/me/",
        f"{api}/admin/orders",
        f"{api}/admin/team/not-an-id",
        f"{api}/admin/team/00000000-0000-0000-0000-000000000000",
        f"{api}/admin/access",
        f"{api}/admin/access/change-path",
        f"{api}/pharmacy/prescriptions",
        f"{api}/uploads/image-url",
        f"{api}/health/deep",
        f"{api}/metrics",
    ]


def stranger_headers(keyed: bool, with_cookie: bool) -> dict[str, str]:
    headers = {"Origin": get_settings().FRONTEND_URL, "Content-Type": "application/json"}
    if keyed:
        headers |= key_headers()
    if with_cookie:
        headers["Cookie"] = "freya_staff=not-a-session; freya_staff_csrf=abc"
        headers["X-CSRF-Token"] = "abc"
    return headers


@pytest.mark.parametrize("with_cookie", [False, True])
@pytest.mark.parametrize("keyed", [False, True])
async def test_a_stranger_cannot_tell_a_private_address_from_a_missing_one(
    raw: httpx.AsyncClient, db_session: AsyncSession, keyed: bool, with_cookie: bool
) -> None:
    addresses = [*await private_addresses(db_session), *OLD_ADDRESSES]
    nothing = f"/{admin_address.new_path()}/{admin_address.new_path()}"
    wrong = []
    for method in METHODS:
        headers = stranger_headers(keyed, with_cookie)
        body = b"{not json" if method in ("POST", "PUT", "PATCH") else b""
        missing = picture(await raw.request(method, nothing, headers=headers, content=body))
        assert missing[0] == 404
        for address in addresses:
            seen = picture(await raw.request(method, address, headers=headers, content=body))
            if seen != missing:
                wrong.append((method, address, seen, missing))
    assert wrong == []


async def test_a_csrf_refusal_does_not_give_an_address_away(
    raw: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    row = await names(db_session)
    headers = key_headers() | {"Cookie": "freya_staff=not-a-session"}
    seen = picture(await raw.post(f"/{row.api_prefix}/admin/step-up", headers=headers))
    missing = picture(await raw.post("/no-such-address/admin/step-up", headers=headers))
    assert seen == missing


async def test_a_preflight_is_answered_as_for_any_address(
    raw: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    row = await names(db_session)
    headers = {"Origin": get_settings().FRONTEND_URL, "Access-Control-Request-Method": "POST"}
    missing = await raw.options("/no-such-address", headers=headers)
    for address in (f"/{row.api_prefix}/admin/me", f"{V}/admin/me"):
        seen = await raw.options(address, headers=headers)
        assert (seen.status_code, seen.content) == (missing.status_code, missing.content)


async def test_a_missing_page_takes_as_long_as_a_private_one(
    raw: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    row = await names(db_session)
    headers = key_headers()
    private, missing = f"/{row.api_prefix}/admin/orders", f"/{admin_address.new_path()}/a/b"
    took: dict[str, list[float]] = {private: [], missing: []}
    for _ in range(60):
        for address in (private, missing):
            started = time.perf_counter()
            await raw.get(address, headers=headers)
            took[address].append(time.perf_counter() - started)
    apart = abs(statistics.median(took[private]) - statistics.median(took[missing]))
    assert apart < 0.008, f"{apart * 1000:.1f} ms apart"


async def test_the_sign_in_works_at_the_private_path_and_nowhere_else(
    new_client: Any, raw: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    who = await person(db_session)
    http: httpx.AsyncClient = new_client()
    assert (await password_step(http, who.email)).json() == {"next": "code"}
    assert (await http.post(f"{S}/auth/code", json={"code": code(who.secret)})).status_code == 200
    assert (await http.get(f"{A}/me")).status_code == 200
    # the same words anywhere else, key and all
    body = {"identifier": who.email, "password": "whatever-it-is"}
    row = await names(db_session)
    for address in (
        f"{V}/staff/auth/sign-in",
        f"/{row.api_prefix}/staff/auth/sign-in",
        f"/{row.api_prefix}/gate/staff/auth/sign-in",
        f"/{admin_address.new_path()}/gate/staff/auth/sign-in",
    ):
        r = await raw.post(address, json=body, headers=key_headers())
        assert r.status_code == 404 and "set-cookie" not in r.headers, address
    # and without the website's key not even at the private path
    unkeyed = await raw.post(f"/{row.admin_path}/gate/staff/auth/sign-in", json=body)
    assert unkeyed.status_code == 404


async def test_a_half_signed_in_visitor_finds_nothing_either(
    new_client: Any, db_session: AsyncSession
) -> None:
    who = await person(db_session)
    http: httpx.AsyncClient = new_client()
    await password_step(http, who.email)  # the code is still missing
    for url in (f"{A}/me", f"{A}/orders", "/health/deep"):
        r = await http.get(url)
        assert (r.status_code, r.json()["error"]["message"]) == (404, "Not Found"), url


async def test_a_staff_session_is_nothing_at_the_declared_addresses(
    new_client: Any, db_session: AsyncSession
) -> None:
    """The cookie sent by hand around the gate (and so around the allow-list) opens nothing."""
    boss = await person(db_session, Role.ADMIN, owner=True)
    http: httpx.AsyncClient = new_client()
    await staff_sign_in(db_session, http, boss.user)
    sent = {DIRECT: "1", "Cookie": f"freya_staff={cookie(http, 'freya_staff')}"}
    assert (await http.get(f"{A}/me", headers=sent)).status_code == 404
    assert (await http.get("/health/deep", headers=sent)).status_code == 401
    token = str(cookie(http, "freya_staff_csrf"))
    upload = await http.post(
        f"{V}/uploads/image-url",
        json={"content_type": "image/png", "size_bytes": 10},
        headers={
            DIRECT: "1",
            "Cookie": f"{sent['Cookie']}; freya_staff_csrf={token}",
            "X-CSRF-Token": token,
        },
    )
    assert upload.status_code == 401, upload.text


async def test_after_sign_in_errors_are_ordinary_and_headers_are_strict(
    new_client: Any, db_session: AsyncSession
) -> None:
    boss = await person(db_session, Role.ADMIN, owner=True)
    http: httpx.AsyncClient = new_client()
    await staff_sign_in(db_session, http, boss.user)
    r = await http.get(f"{A}/me", headers={"Origin": get_settings().FRONTEND_URL})
    assert r.status_code == 200
    assert not [h for h in r.headers if h.startswith("access-control-")]
    for name, value in {
        "cache-control": "no-store",
        "content-security-policy": "default-src 'none'; frame-ancestors 'none'",
        "referrer-policy": "no-referrer",
        "x-content-type-options": "nosniff",
        "x-frame-options": "DENY",
        "permissions-policy": "camera=(), microphone=(), geolocation=()",
        "cross-origin-opener-policy": "same-origin",
        "x-robots-tag": "noindex, nofollow",
    }.items():
        assert r.headers[name] == value, name
    missing = await http.get(f"{A}/team/00000000-0000-0000-0000-000000000000")
    assert missing.json()["error"]["message"] == "No such member of staff."
    assert (await http.delete(f"{A}/me")).status_code == 405
    assert (await http.get(f"{A}/team/not-an-id")).status_code == 422
    # the development invite page runs its one script under a nonce
    page = await http.get(f"{S}/invite/page")
    policy = page.headers["content-security-policy"]
    nonce = policy.split("'nonce-")[1].split("'")[0]
    assert f'<script nonce="{nonce}">' in page.text and "unsafe" not in policy


async def test_every_change_needs_the_token_and_our_own_origin(
    new_client: Any, db_session: AsyncSession
) -> None:
    boss = await person(db_session, Role.ADMIN, owner=True)
    http: httpx.AsyncClient = new_client()
    await staff_sign_in(db_session, http, boss.user)
    url = f"{A}/access/reveal-path"
    own = {"Origin": get_settings().FRONTEND_URL}
    assert (await http.post(url, headers=own)).status_code == 200
    for theirs in ({"Origin": "https://evil.example"}, {"Sec-Fetch-Site": "cross-site"}):
        assert (await http.post(url, headers=theirs)).status_code == 404, theirs
    token = str(cookie(http, "freya_staff_csrf"))
    plain = httpx.AsyncClient(transport=http._transport, base_url="http://test")  # noqa: SLF001
    row = await names(db_session)
    session = f"freya_staff={cookie(http, 'freya_staff')}; freya_staff_csrf={token}"
    for sent, wanted in ((None, 403), ("guess", 403), (token, 200)):
        headers = key_headers() | {"Cookie": session} | ({"X-CSRF-Token": sent} if sent else {})
        r = await plain.post(f"/{row.api_prefix}/admin/access/reveal-path", headers=headers)
        assert r.status_code == wanted, f"{sent}: {r.text}"
    await plain.aclose()


async def test_what_the_website_server_is_told(
    raw: httpx.AsyncClient, new_client: Any, db_session: AsyncSession
) -> None:
    row = await names(db_session)
    assert picture(await raw.get("/internal/gate/config")) == picture(await raw.get("/nowhere/x/y"))
    wrong_key = {"X-Freya-Gate-Key": "x" * 40}
    assert (await raw.get("/internal/gate/config", headers=wrong_key)).status_code == 404
    r = await raw.get("/internal/gate/config", headers=key_headers())
    assert r.json() == {"path": row.admin_path, "api": row.api_prefix}
    ask = key_headers() | {"X-Freya-Gate-Segment": row.admin_path}
    r = await raw.get("/internal/gate/check", headers=ask)
    assert r.json() == {"current": True, "signed_in": False, "api": row.api_prefix}
    r = await raw.get("/internal/gate/check", headers=ask | {"X-Freya-Gate-Segment": "other"})
    assert r.json() == {"current": False, "signed_in": False, "api": None}
    boss = await person(db_session, Role.ADMIN, owner=True)
    http: httpx.AsyncClient = new_client()
    await staff_sign_in(db_session, http, boss.user)
    r = await raw.get(
        "/internal/gate/check",
        headers=ask | {"Cookie": f"freya_staff={cookie(http, 'freya_staff')}"},
    )
    assert r.json()["signed_in"] is True


async def test_no_log_line_holds_a_private_address(
    raw: httpx.AsyncClient, new_client: Any, db_session: AsyncSession
) -> None:
    row = await names(db_session)
    row.admin_path = admin_address.new_path()
    await db_session.flush()
    lines: list[str] = []

    class Keep(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            lines.append(f"{record.getMessage()} {record.__dict__.get('path')}")

    keeper = Keep()
    logging.getLogger("freya.access").addHandler(keeper)
    try:
        who = await person(db_session)
        http: httpx.AsyncClient = new_client()
        await password_step(http, who.email)
        await http.post(f"{S}/auth/code", json={"code": code(who.secret)})
        await http.get(f"{A}/me")
        await raw.get(f"/{row.api_prefix}/admin/me", headers=key_headers())
    finally:
        logging.getLogger("freya.access").removeHandler(keeper)
    assert len(lines) >= 4
    assert not [line for line in lines if row.admin_path in line or row.api_prefix in line]


async def test_nothing_the_public_can_read_holds_a_private_address(
    raw: httpx.AsyncClient, new_client: Any, db_session: AsyncSession
) -> None:
    row = await names(db_session)
    row.admin_path = admin_address.new_path()
    await db_session.flush()
    private = (row.admin_path, row.api_prefix)
    FakeSmsProvider.outbox.clear()
    seen = []
    for address in (
        "/health",
        "/health/ready",
        "/openapi.json",
        "/docs",
        "/robots.txt",
        "/sitemap.xml",
        "/admin",
        f"{V}/site-info",
        f"{V}/home",
        f"{V}/categories",
        f"{V}/products",
        f"{V}/sellers",
        f"{V}/admin/me",
        f"{V}/me",
        f"{V}/nothing",
    ):
        r = await raw.get(address, headers={"Origin": get_settings().FRONTEND_URL})
        seen.append(f"{address} {r.headers} {r.text}")
    # a member of staff trying the customers' log in learns nothing either
    who = await person(db_session)
    r = await raw.post(f"{V}/auth/login", json={"identifier": who.email, "password": "no"})
    seen.append(f"{r.headers} {r.text}")
    await raw.post(f"{V}/auth/otp/request", json={"phone": who.phone, "purpose": "login"})
    seen.append(str(FakeSmsProvider.outbox))
    for text in seen:
        assert not [name for name in private if name in text], text[:200]


async def test_a_guessable_address_keeps_a_live_admin_shut(
    raw: httpx.AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    access = build_access_service(db_session)
    row = await access.row()
    await go_live(db_session, monkeypatch, "production")
    good = row.admin_path
    assert await access.check_at_start() is True
    r = await raw.get("/internal/gate/config", headers=key_headers())
    assert r.json()["path"] == good
    body = {"identifier": "nobody@example.com", "password": "made-up"}
    for weak in ("staff-desk", "admin", "backoffice", "q7" * 8):
        row.admin_path = weak
        await db_session.flush()
        assert await access.check_at_start() is False, weak
        r = await raw.get("/internal/gate/config", headers=key_headers())
        assert r.json() == {"path": None, "api": None}, weak
        r = await raw.post(f"/{weak}/gate/staff/auth/sign-in", json=body, headers=key_headers())
        assert r.json()["error"]["message"] == "Not Found", weak
    row.admin_path = good
    await db_session.flush()
    r = await raw.post(f"/{good}/gate/staff/auth/sign-in", json=body, headers=key_headers())
    assert r.json()["error"]["code"] == "sign_in_failed"


@pytest.mark.parametrize(
    ("env", "given", "kept"),
    [("development", "", "staff-desk"), ("development", "my-own-desk", "my-own-desk")],
)
async def test_a_fresh_install_takes_its_address_from_the_setting(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch, env: str, given: str, kept: str
) -> None:
    monkeypatch.setattr(get_settings(), "ADMIN_PATH_DEFAULT", given)
    row = await build_access_service(db_session).row()
    assert row.admin_path == kept and not admin_address.guessable(row.api_prefix)
    # read once: changing the setting later changes nothing
    monkeypatch.setattr(get_settings(), "ADMIN_PATH_DEFAULT", "something-else")
    assert (await build_access_service(db_session).row()).admin_path == kept


async def test_a_fresh_live_install_gets_a_random_address(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ENV", "production")
    monkeypatch.setattr(get_settings(), "ADMIN_PATH_DEFAULT", "")
    row = await build_access_service(db_session).row()
    assert len(row.admin_path) == 32 and not admin_address.guessable(row.admin_path)


async def test_a_live_server_publishes_no_api_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    """Chosen: the documents with the admin routes are not served at all outside development."""
    monkeypatch.setattr(get_settings(), "ENV", "production")
    transport = httpx.ASGITransport(app=create_app(), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        missing = picture(await http.get("/nothing-here"))
        for address in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
            assert picture(await http.get(address)) == missing, address
