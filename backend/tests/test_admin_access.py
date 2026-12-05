"""Admin phase 3: Access and security. The owner's screen, the private link, the office
allow-list and the server console commands.

Phase: admin 3
"""

import json
import re
import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import admin_address
from app.core.config import get_settings
from app.core.permissions import Role
from app.core.staff_permissions import KEYS
from app.main import create_app
from app.modules.admin.staff_dependencies import build_access_service
from scripts import admin_allowlist_off, show_admin_path
from tests.factories.front_door import cookie, go_live, key_headers, names
from tests.factories.staff import staff_sign_in
from tests.factories.staff_flow import (
    REASON,
    A,
    Clock,
    S,
    at,
    code,
    outcome,
    person,
    scalar,
    sign_in,
    step_up,
)

ACCESS = f"{A}/access"
CHANGE = {"reason": REASON, "confirm": "CHANGE PATH"}
HERE = "127.0.0.1"  # where the test client connects from
ELSEWHERE = "198.51.100.9"
__all__ = ["at"]


async def owner(new_client: Any, session: AsyncSession, *, stepped_up: bool = True) -> Any:
    boss = await person(session, Role.ADMIN, owner=True)
    http: httpx.AsyncClient = new_client()
    await staff_sign_in(session, http, boss.user, stepped_up=stepped_up)
    return boss, http


def endpoints() -> list[tuple[str, str]]:
    paths = create_app().openapi()["paths"]
    return sorted(
        (method.upper(), re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path))
        for path, item in paths.items()
        if path == ACCESS or path.startswith(f"{ACCESS}/")
        for method in item
    )


@pytest.mark.parametrize("role", [Role.ADMIN, Role.SUPPORT, Role.FINANCE])
async def test_only_the_owner_whatever_permissions_somebody_holds(
    new_client: Any, db_session: AsyncSession, role: Role
) -> None:
    who = await person(db_session, role)
    http: httpx.AsyncClient = new_client()
    await staff_sign_in(db_session, http, who.user)
    # every key there is, written straight into the database
    for key in KEYS:
        await db_session.execute(
            text(
                "INSERT INTO staff_permission_overrides (id, staff_id, permission_key, level) "
                "SELECT gen_random_uuid(), id, :k, 'approve' FROM staff_members "
                "WHERE user_id = :u"
            ),
            {"k": key, "u": who.id},
        )
    assert len(endpoints()) == 7
    for method, url in endpoints():
        r = await http.request(method, url, json={})
        assert outcome(r) == (403, "forbidden"), f"{method} {url}: {r.text}"


async def test_the_owner_flag_stands_even_if_the_permission_were_given(
    new_client: Any, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.core.staff_permissions.never_allowed", lambda role, key: False)
    who = await person(db_session, Role.ADMIN)
    http: httpx.AsyncClient = new_client()
    await staff_sign_in(db_session, http, who.user)
    await db_session.execute(
        text(
            "INSERT INTO staff_permission_overrides (id, staff_id, permission_key, level) "
            "SELECT gen_random_uuid(), id, 'access', 'approve' FROM staff_members "
            "WHERE user_id = :u"
        ),
        {"u": who.id},
    )
    assert "access" in (await http.get(f"{A}/me")).json()["permissions"]
    for method, url in endpoints():
        r = await http.request(method, url, json={})
        assert outcome(r) == (403, "forbidden"), f"{method} {url}: {r.text}"


async def test_the_screen(new_client: Any, db_session: AsyncSession, at: Clock) -> None:
    boss = await person(db_session, Role.ADMIN, owner=True)
    row = await names(db_session)
    row.admin_path = admin_address.new_path()
    await db_session.flush()
    http = await sign_in(new_client, boss, at)
    r = await http.get(ACCESS)
    assert r.status_code == 200, r.text
    seen = r.json()
    assert row.admin_path not in r.text and row.api_prefix not in r.text
    assert seen["link_masked"].endswith("/••••••••")
    assert seen["link_changed_at"] is None and seen["link_changes_left_today"] == 3
    assert seen["two_factor_required"] is True
    assert (seen["lockout"]["failed_tries"], seen["lockout"]["locked_minutes"]) == (5, 15)
    assert seen["sessions"] == {"idle_minutes": 30, "absolute_hours": 12}
    assert seen["session_bounds"]["idle_minutes_max"] == 120
    assert seen["allow_list"]["enabled"] is False and seen["allow_list"]["entries"] == []
    assert seen["allow_list"]["your_address"] == HERE and seen["allow_list"]["warning"]
    assert seen["active_sessions"] == 1
    tried = seen["recent_sign_ins"]
    assert {(a["account"], a["step"], a["result"]) for a in tried} >= {
        (boss.email, "password", "ok"),
        (boss.email, "code", "ok"),
    }
    assert len(tried) <= 20


async def test_session_limits(new_client: Any, db_session: AsyncSession) -> None:
    _, http = await owner(new_client, db_session)
    url = f"{ACCESS}/session-limits"
    good = {"idle_minutes": 15, "absolute_hours": 8, "reason": REASON}
    assert (await http.put(url, json=good)).json() == {"idle_minutes": 15, "absolute_hours": 8}
    for bad in ({"idle_minutes": 9}, {"idle_minutes": 121}, {"absolute_hours": 25}):
        assert (await http.put(url, json={**good, **bad})).status_code == 422, bad


async def test_showing_the_link_is_recorded(new_client: Any, db_session: AsyncSession) -> None:
    boss, http = await owner(new_client, db_session, stepped_up=False)
    row = await names(db_session)
    row.admin_path = admin_address.new_path()
    await db_session.flush()
    r = await http.post(f"{ACCESS}/reveal-path")
    assert r.json() == {"link": f"{get_settings().FRONTEND_URL}/{row.admin_path}"}
    assert r.headers["cache-control"] == "no-store"
    written = await scalar(
        db_session,
        "SELECT count(*) FROM audit_logs WHERE action = 'admin.path_revealed' "
        "AND actor_user_id = :u",
        u=boss.id,
    )
    assert written == 1
    whole = await scalar(db_session, "SELECT json_agg(a)::text FROM audit_logs a")
    assert row.admin_path not in whole


async def test_changing_the_link(new_client: Any, db_session: AsyncSession, at: Clock) -> None:
    boss = await person(db_session, Role.ADMIN, owner=True)
    colleague = await person(db_session)
    mine = await sign_in(new_client, boss, at)
    theirs = await sign_in(new_client, colleague, at)
    raw = httpx.AsyncClient(transport=mine._transport, base_url="http://test")  # noqa: SLF001
    row = await names(db_session)
    old, prefix = row.admin_path, row.api_prefix
    url = f"{ACCESS}/change-path"
    assert outcome(await mine.post(url, json=CHANGE)) == (403, "step_up_required")
    await step_up(mine, boss, at)
    for bad, wanted in (
        ({**CHANGE, "confirm": "change"}, "confirmation_wrong"),
        ({"confirm": "CHANGE PATH"}, "validation_error"),
    ):
        assert outcome(await mine.post(url, json=bad)) == (422, wanted)
    at.advance(seconds=5)
    r = await mine.post(url, json=CHANGE)
    assert r.status_code == 200, r.text
    new = (await names(db_session)).admin_path
    assert new != old and len(new) == 32 and (await names(db_session)).api_prefix == prefix
    assert r.json() == {"link": f"{get_settings().FRONTEND_URL}/{new}"}
    # the owner's browser gets its cookies at the new address
    given = [c for c in r.headers.get_list("set-cookie") if c.startswith("freya_staff=")]
    assert {c.lower().split("path=")[1].split(";")[0] for c in given} == {f"/{new}", f"/{prefix}"}
    # the old address is nothing at once, the new one signs people in
    body = {"identifier": colleague.email, "password": "not-the-password"}
    gone = await raw.post(f"/{old}/gate/staff/auth/sign-in", json=body, headers=key_headers())
    assert (gone.status_code, gone.json()["error"]["message"]) == (404, "Not Found")
    there = await raw.post(f"/{new}/gate/staff/auth/sign-in", json=body, headers=key_headers())
    assert there.json()["error"]["code"] == "sign_in_failed"
    # nobody is signed out, and everybody else is told
    told = await theirs.get(f"{A}/me")
    assert told.status_code == 200 and told.json()["link_changed_at"]
    assert any(f"Path=/{new};" in c for c in told.headers.get_list("set-cookie"))
    assert (await mine.get(f"{A}/me")).json()["link_changed_at"] is None
    at.advance(seconds=5)
    later = await sign_in(new_client, await person(db_session), at)
    assert (await later.get(f"{A}/me")).json()["link_changed_at"] is None
    # three a day
    await step_up(mine, boss, at)
    for _ in range(2):
        assert (await mine.post(url, json=CHANGE)).status_code == 200
    assert (await mine.get(ACCESS)).json()["link_changes_left_today"] == 0
    kept = (await names(db_session)).admin_path
    assert outcome(await mine.post(url, json=CHANGE)) == (429, "too_many_changes")
    assert (await names(db_session)).admin_path == kept
    rows = await scalar(
        db_session,
        "SELECT count(*) FROM audit_logs WHERE action = 'admin.path_changed' "
        "AND actor_user_id = :u AND reason = :r",
        u=boss.id,
        r=REASON,
    )
    assert rows == 3
    whole = await scalar(db_session, "SELECT json_agg(a)::text FROM audit_logs a")
    assert kept not in whole and new not in whole
    await raw.aclose()


async def entry(http: httpx.AsyncClient, address: str, **more: Any) -> httpx.Response:
    body = {"address": address, "label": "Office", "reason": REASON} | more
    return await http.post(f"{ACCESS}/allow-list/entries", json=body)


async def switch(http: httpx.AsyncClient, enabled: bool, **sent: Any) -> httpx.Response:
    return await http.put(
        f"{ACCESS}/allow-list", json={"enabled": enabled, "reason": REASON}, **sent
    )


async def test_the_allow_list_never_locks_the_owner_out(
    new_client: Any, db_session: AsyncSession
) -> None:
    _, http = await owner(new_client, db_session)
    assert outcome(await switch(http, True)) == (409, "allowlist_refused")  # empty
    refused = await entry(http, "203.0.113.7")  # not mine
    assert outcome(refused) == (409, "allowlist_refused") and HERE in refused.text
    for wide in ("0.0.0.0/0", "::/0", "127.0.0.0/8", "10.0.0.0/23", "2001:db8::/48", "office"):
        assert outcome(await entry(http, wide)) == (422, "bad_address"), wide
    r = await entry(http, "127.0.0.9/24")
    assert r.status_code == 201, r.text
    assert r.json()["entries"][0]["address"] == "127.0.0.0/24"
    assert r.json()["entries"][0]["covers_you"] is True and r.json()["warning"]
    assert outcome(await entry(http, "127.0.0.1/24")) == (422, "bad_address")  # there already
    assert (await switch(http, True)).json()["enabled"] is True
    both = (await entry(http, "203.0.113.0/24")).json()["entries"]
    other = next(e["id"] for e in both if e["address"] == "203.0.113.0/24")
    mine = r.json()["entries"][0]["id"]
    remove = f"{ACCESS}/allow-list/entries"
    why = {"reason": REASON}
    assert outcome(await http.post(f"{remove}/{mine}/remove", json=why)) == (
        409,
        "allowlist_refused",
    )
    assert len((await http.post(f"{remove}/{other}/remove", json=why)).json()["entries"]) == 1
    assert outcome(await http.post(f"{remove}/{other}/remove", json=why)) == (404, "not_found")
    # with a second entry that covers the owner, the first may go
    assert (await entry(http, HERE)).status_code == 201
    assert (await http.post(f"{remove}/{mine}/remove", json=why)).status_code == 200
    assert (await switch(http, False)).json()["enabled"] is False
    for action, count in (
        ("admin.allowlist_added", 3),
        ("admin.allowlist_removed", 2),
        ("admin.allowlist_on", 1),
        ("admin.allowlist_off", 1),
    ):
        found = await scalar(
            db_session, "SELECT count(*) FROM audit_logs WHERE action = :a", a=action
        )
        assert found == count, action


async def test_changing_the_list_needs_a_fresh_code_and_a_reason(
    new_client: Any, db_session: AsyncSession
) -> None:
    _, tired = await owner(new_client, db_session, stepped_up=False)
    assert outcome(await switch(tired, True)) == (403, "step_up_required")
    assert outcome(await entry(tired, HERE)) == (403, "step_up_required")


async def test_other_addresses_find_nothing(
    new_client: Any, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    boss, http = await owner(new_client, db_session)
    assert (await entry(http, HERE)).status_code == 201
    assert (await switch(http, True)).status_code == 200
    row = await names(db_session)
    body = {"identifier": boss.email, "password": "not-the-password"}
    door = f"/{row.admin_path}/gate/staff/auth/sign-in"

    async def from_(address: str, header: str | None = None) -> tuple[int, int, bool]:
        """(a signed in call, the sign-in page's call, may the pages be shown) from there."""
        transport = httpx.ASGITransport(app=http_app, client=(address, 5000))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as far:
            sent = key_headers() | ({"X-Forwarded-For": header} if header else {})
            session = {"Cookie": f"freya_staff={cookie(http, 'freya_staff')}"}
            me = await far.get(f"/{row.api_prefix}/admin/me", headers=sent | session)
            far.cookies.clear()  # the sign-in page is asked by somebody with nothing
            tried = await far.post(door, json=body, headers=sent)
            ask = sent | {"X-Freya-Gate-Segment": row.admin_path}
            check = (await far.get("/internal/gate/check", headers=ask)).json()
            return me.status_code, tried.status_code, check["current"]

    http_app = http._transport.app  # type: ignore[attr-defined]  # noqa: SLF001
    shut = (404, 404, False)
    open_ = (200, 401, True)
    # development: the connection's own address; a forwarding header is ignored
    assert get_settings().TRUSTED_PROXY_COUNT == 0
    assert await from_(HERE) == open_
    assert await from_(ELSEWHERE) == shut
    assert await from_(ELSEWHERE, header=HERE) == shut  # a spoofed header
    assert await from_(HERE, header=ELSEWHERE) == open_
    # one proxy: only what it added (the right hand end) counts
    monkeypatch.setattr(get_settings(), "TRUSTED_PROXY_COUNT", 1)
    assert await from_("10.0.0.2", header=HERE) == open_
    assert await from_("10.0.0.2", header=f"{HERE}, {ELSEWHERE}") == shut
    assert await from_(HERE) == shut  # no header at all: unknown, so nobody
    # another header, if that is what the proxy writes
    monkeypatch.setattr(get_settings(), "TRUSTED_PROXY_HEADER", "cf-connecting-ip")
    assert await from_("10.0.0.2", header=HERE) == shut


async def test_a_live_server_without_a_proxy_setting_refuses_the_list(
    new_client: Any, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, http = await owner(new_client, db_session)
    assert (await entry(http, HERE)).status_code == 201
    await go_live(db_session, monkeypatch, "production")
    refused = await switch(http, True)
    assert outcome(refused) == (409, "allowlist_refused")
    assert "TRUSTED_PROXY_COUNT" in refused.text
    # and if it were on all the same, it admits nobody rather than everybody
    access = build_access_service(db_session)
    row = await access.row()
    row.allowlist_enabled = True
    assert await access.admits(row, HERE) is False


async def test_the_console_commands(
    app_db: async_sessionmaker[AsyncSession], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.core.database.SessionLocal", app_db)
    first = await show_admin_path.run(False)
    assert first[1].endswith("/staff-desk")
    again = await show_admin_path.run(False)
    assert again == first
    reset = await show_admin_path.run(True)
    link = reset[1]
    new = link.rsplit("/", 1)[1]
    assert not admin_address.guessable(new)
    assert (await show_admin_path.run(False))[1] == link
    async with app_db() as session:
        row = await build_access_service(session).row()
        assert row.admin_path == new and row.changed_by is None
        row.allowlist_enabled = True
        await session.commit()
    assert await admin_allowlist_off.run() is True
    assert await admin_allowlist_off.run() is False
    async with app_db() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT action, actor_role, json_build_array(before, after)::text AS kept "
                    "FROM audit_logs ORDER BY created_at"
                )
            )
        ).all()
    assert [(r.action, r.actor_role) for r in rows] == [
        ("admin.path_reset_console", "console"),
        ("admin.allowlist_off", "console"),
    ]
    assert new not in json.dumps([r.kept for r in rows])


async def test_resetting_from_the_console_ends_the_old_addresses(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    who = await person(db_session)
    http = await sign_in(new_client, who, at)
    raw = httpx.AsyncClient(transport=http._transport, base_url="http://test")  # noqa: SLF001
    row = await names(db_session)
    old_path, old_api = row.admin_path, row.api_prefix
    await build_access_service(db_session).reset_from_console()
    session = key_headers() | {"Cookie": f"freya_staff={cookie(http, 'freya_staff')}"}
    assert (await raw.get(f"/{old_api}/admin/me", headers=session)).status_code == 404
    r = await raw.post(f"/{old_path}/gate/staff/auth/code", headers=key_headers(), json={})
    assert r.json()["error"]["message"] == "Not Found"
    at.advance(seconds=31)
    r = await http.post(
        f"{S}/auth/sign-in", json={"identifier": who.email, "password": "Not-it-at-all-123"}
    )
    assert r.json()["error"]["code"] == "sign_in_failed"  # the new address answers
    assert code(who.secret)
    await raw.aclose()
