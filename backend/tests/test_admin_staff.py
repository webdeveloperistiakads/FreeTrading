"""Admin phase 1: one owner, a permission on every admin route, 403 without it, the audit log and
GET /admin/me.

Phase: admin 1
"""

import re
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest
import pytest_asyncio
from fastapi import APIRouter, FastAPI
from fastapi.routing import iter_route_contexts
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import ADMIN_PREFIXES, undeclared_admin_routes
from app.core.audit_context import device_of
from app.core.permissions import Role
from app.core.staff_permissions import Level, StaffRole, effective_permissions, navigation
from app.main import app
from app.modules.admin.dependencies import build_admin_service, build_staff_service
from app.modules.admin.exceptions import (
    NotForThisRole,
    OwnerExists,
    OwnerOnly,
    OwnerProtected,
)
from app.modules.admin.schemas import Staff
from conftest import LoggedIn
from tests.factories import DEFAULT_PASSWORD, create_user, csrf_headers

A = "/api/v1/admin"
CHROME = "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"

Member = Callable[..., Any]


@pytest_asyncio.fixture(loop_scope="session")
async def member(db_session: AsyncSession, new_client: Any) -> AsyncIterator[Member]:
    """A signed in member of staff with the given old role: member(Role.SUPPORT)."""
    clients: list[httpx.AsyncClient] = []

    async def make(*roles: Role) -> LoggedIn:
        user = await create_user(db_session, roles=roles, name="Staff Person")
        http: httpx.AsyncClient = new_client()
        clients.append(http)
        r = await http.post(
            "/api/v1/auth/login", json={"identifier": user.phone, "password": DEFAULT_PASSWORD}
        )
        assert r.status_code == 200, r.text
        http.headers.update(csrf_headers(http))
        return LoggedIn(user=user, password=DEFAULT_PASSWORD, client=http)

    yield make
    for http in clients:
        await http.aclose()


async def count(session: AsyncSession, sql: str, **values: Any) -> int:
    return int((await session.execute(text(sql), values)).scalar_one())


def acting(who: LoggedIn, role: str = "admin") -> Staff:
    return Staff(user_id=who.user.id, role=role)


# ------------------------------------------------------------------ exactly one owner
async def test_there_cannot_be_a_second_owner(
    admin_user: LoggedIn, member: Member, db_session: AsyncSession
) -> None:
    other = await member(Role.ADMIN)
    staff = build_staff_service(db_session)
    with pytest.raises(OwnerExists):
        await staff.make_owner(other.user.id)
    await staff.make_owner(admin_user.user.id)  # naming the owner again changes nothing
    with pytest.raises(IntegrityError, match="uq_staff_members_one_owner"):
        async with db_session.begin_nested():
            await db_session.execute(
                text("UPDATE staff_members SET role = 'owner' WHERE user_id = :u"),
                {"u": other.user.id},
            )
    assert await count(db_session, "SELECT count(*) FROM staff_members WHERE role = 'owner'") == 1


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE staff_members SET role = 'co_admin' WHERE user_id = :u",
        "UPDATE staff_members SET status = 'disabled' WHERE user_id = :u",
        "DELETE FROM staff_members WHERE user_id = :u",
        "UPDATE users SET status = 'blocked' WHERE id = :u",
        "UPDATE users SET deleted_at = now() WHERE id = :u",
    ],
)
async def test_the_database_keeps_the_last_owner(
    admin_user: LoggedIn, db_session: AsyncSession, statement: str
) -> None:
    with pytest.raises(IntegrityError, match="owner"):
        async with db_session.begin_nested():
            await db_session.execute(text(statement), {"u": admin_user.user.id})
            await db_session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))


async def test_ownership_can_move_inside_one_transaction(
    admin_user: LoggedIn, member: Member, db_session: AsyncSession
) -> None:
    other = await member(Role.ADMIN)
    async with db_session.begin_nested():
        for role, who in (("co_admin", admin_user), ("owner", other)):
            await db_session.execute(
                text("UPDATE staff_members SET role = :r WHERE user_id = :u"),
                {"r": role, "u": who.user.id},
            )
        await db_session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
        await db_session.execute(text("SET CONSTRAINTS ALL DEFERRED"))


async def test_nobody_blocks_signs_out_or_demotes_the_owner(
    admin_user: LoggedIn, member: Member
) -> None:
    co = await member(Role.ADMIN)
    owner = admin_user.user.id
    for path in ("block", "reset-sessions"):
        r = await co.client.post(f"{A}/users/{owner}/{path}")
        assert (r.status_code, r.json()["error"]["code"]) == (409, "owner_protected"), r.text
    r = await co.client.put(f"{A}/users/{owner}/roles", json={"roles": ["customer"]})
    assert (r.status_code, r.json()["error"]["details"]) == (403, {"permission": "team:approve"})


async def test_only_the_owner_changes_other_staff(
    admin_user: LoggedIn, member: Member, db_session: AsyncSession
) -> None:
    co = await member(Role.ADMIN)
    support = await member(Role.SUPPORT)
    customer = await create_user(db_session)
    r = await co.client.post(f"{A}/users/{support.user.id}/block")
    assert (r.status_code, r.json()["error"]["details"]) == (403, {"permission": "team:approve"})
    assert (await co.client.post(f"{A}/users/{customer.id}/block")).status_code == 200
    r = await admin_user.client.put(
        f"{A}/users/{support.user.id}/roles", json={"roles": ["finance"]}
    )
    assert r.status_code == 200, r.text
    me = (await support.client.get(f"{A}/me")).json()
    assert me["role"] == "finance" and set(me["permissions"]) == {"payouts", "cod", "reports"}
    r = await admin_user.client.put(
        f"{A}/users/{support.user.id}/roles", json={"roles": ["customer"]}
    )
    assert r.status_code == 200, r.text
    assert (await support.client.get(f"{A}/me")).status_code == 403
    assert (
        await count(
            db_session,
            "SELECT count(*) FROM staff_members WHERE user_id = :u AND status = 'disabled'",
            u=support.user.id,
        )
        == 1
    )


# ------------------------------------------------------------------ every route has a permission
def staff_routes() -> list[tuple[str, str, tuple[str, str]]]:
    def declared(dependant: Any) -> tuple[str, str] | None:
        for child in dependant.dependencies:
            found = getattr(child.call, "permission", None) or declared(child)
            if found:
                return found
        return None

    out = []
    for context in iter_route_contexts(app.routes):
        dependant = getattr(context, "dependant", None)
        path = context.path or ""
        if dependant is not None and path.startswith(ADMIN_PREFIXES):
            permission = declared(dependant)
            assert permission, path
            out += [(method, path, permission) for method in sorted(context.methods or ())]
    return out


def test_every_admin_route_declares_a_permission() -> None:
    assert undeclared_admin_routes(app.routes) == []
    assert len(staff_routes()) > 95


def test_a_route_without_a_permission_is_found() -> None:
    router = APIRouter()

    @router.get("/open")
    async def open_route() -> None:
        return None

    broken = FastAPI()
    broken.include_router(router, prefix="/api/v1/admin")
    assert undeclared_admin_routes(broken.routes) == ["GET /api/v1/admin/open"]


async def test_without_the_permission_every_route_answers_403_and_names_it(
    admin_user: LoggedIn, member: Member, db_session: AsyncSession
) -> None:
    nobody = await member(Role.PHARMACIST)
    await build_staff_service(db_session).set_override(
        acting(admin_user), nobody.user.id, "pharmacy", "none"
    )
    wrong = []
    for method, path, (key, level) in staff_routes():
        if key == "*":
            continue
        url = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)
        r = await nobody.client.request(method, url)
        body = r.json().get("error", {}) if r.status_code == 403 else {}
        if body.get("details") != {"permission": f"{key}:{level}"}:
            wrong.append(f"{method} {path}: {r.status_code} {r.text[:150]}")
        else:
            assert set(body) == {"code", "message", "details", "request_id"}
    assert wrong == []


async def test_view_edit_and_approve_are_separate(
    admin_user: LoggedIn, member: Member, db_session: AsyncSession
) -> None:
    who = await member(Role.SUPPORT)  # orders: view only
    http = who.client
    move = f"{A}/seller-orders/FT-000000-0000-A/status"
    cancel = f"{A}/orders/FT-000000-0000/cancel"

    async def asked(method: str, url: str) -> tuple[int, str | None]:
        r = await http.request(method, url, json={})
        error = r.json().get("error", {}) if r.status_code >= 400 else {}
        return r.status_code, error.get("details", {}).get("permission")

    assert (await asked("GET", f"{A}/orders"))[0] == 200
    assert await asked("POST", move) == (403, "orders:edit")
    assert await asked("POST", cancel) == (403, "orders:approve")
    staff = build_staff_service(db_session)
    await staff.set_override(acting(admin_user), who.user.id, "orders", "edit")
    assert (await asked("POST", move))[0] == 422  # allowed in: the empty body is the problem
    assert await asked("POST", cancel) == (403, "orders:approve")
    await staff.set_override(acting(admin_user), who.user.id, "orders", "approve")
    assert (await asked("POST", cancel))[0] == 422
    await staff.set_override(acting(admin_user), who.user.id, "orders", "none")
    assert await asked("GET", f"{A}/orders") == (403, "orders:view")
    await staff.set_override(acting(admin_user), who.user.id, "orders", None)
    assert (await asked("GET", f"{A}/orders"))[0] == 200


async def test_system_permissions_stay_where_they_belong(
    admin_user: LoggedIn, member: Member, db_session: AsyncSession
) -> None:
    co = await member(Role.ADMIN)
    support = await member(Role.SUPPORT)
    staff = build_staff_service(db_session)
    for key in ("team", "access"):
        with pytest.raises(NotForThisRole):
            await staff.set_override(acting(admin_user), co.user.id, key, "view")
    with pytest.raises(NotForThisRole):
        await staff.set_override(acting(admin_user), support.user.id, "audit", "view")
    with pytest.raises(OwnerOnly):
        await staff.set_override(acting(co), support.user.id, "returns", "view")
    with pytest.raises(OwnerProtected):
        await staff.set_override(acting(admin_user), admin_user.user.id, "orders", "none")
    assert (await co.client.get(f"{A}/audit")).status_code == 403
    await staff.set_override(acting(admin_user), co.user.id, "audit", "view")
    assert (await co.client.get(f"{A}/audit")).status_code == 200
    # even a row put there by hand gives nobody the team
    await db_session.execute(
        text(
            "INSERT INTO staff_permission_overrides (id, staff_id, permission_key, level) "
            "SELECT gen_random_uuid(), id, 'team', 'approve' FROM staff_members WHERE user_id = :u"
        ),
        {"u": co.user.id},
    )
    assert "team" not in (await co.client.get(f"{A}/me")).json()["permissions"]


async def test_disabled_staff_may_do_nothing(
    admin_user: LoggedIn, member: Member, db_session: AsyncSession
) -> None:
    co = await member(Role.ADMIN)
    await db_session.execute(
        text("UPDATE staff_members SET status = 'disabled' WHERE user_id = :u"), {"u": co.user.id}
    )
    for url in (f"{A}/me", f"{A}/orders", "/health/deep"):
        assert (await co.client.get(url)).status_code == 403, url


# ------------------------------------------------------------------ GET /admin/me
@pytest.mark.parametrize(
    ("old", "role"),
    [
        (Role.ADMIN, StaffRole.CO_ADMIN),
        (Role.OPERATIONS, StaffRole.OPERATIONS),
        (Role.FINANCE, StaffRole.FINANCE),
        (Role.SUPPORT, StaffRole.SUPPORT),
        (Role.PHARMACIST, StaffRole.PHARMACIST),
    ],
)
async def test_me_lists_exactly_what_the_role_may_see(
    member: Member, old: Role, role: StaffRole
) -> None:
    who = await member(old)
    me = (await who.client.get(f"{A}/me")).json()
    expected = effective_permissions(role)
    assert me["role"] == role and me["status"] == "active"
    assert (me["owner"], me["two_factor"], me["must_set_up_2fa"]) == (False, False, True)
    assert me["permissions"] == {k: v.word for k, v in expected.items()}
    assert [(n["group"], n["id"], n["label"]) for n in me["nav"]] == navigation(expected)


async def test_me_for_the_owner_and_for_nobody(
    admin_user: LoggedIn, customer_user: LoggedIn, client: httpx.AsyncClient
) -> None:
    me = (await admin_user.client.get(f"{A}/me")).json()
    assert me["owner"] and me["role"] == "owner" and len(me["nav"]) == 30
    assert set(me["permissions"].values()) == {Level.APPROVE.word}
    r = await customer_user.client.get(f"{A}/me")
    assert (r.status_code, r.json()["error"]["details"]) == (403, {"permission": "staff:view"})
    assert (await client.get(f"{A}/me")).status_code == 401


# ------------------------------------------------------------------ the audit log
async def test_a_write_is_audited_and_a_refused_one_is_not(
    admin_user: LoggedIn, db_session: AsyncSession
) -> None:
    http = admin_user.client
    rows = "SELECT count(*) FROM audit_logs WHERE action = 'brand.add'"
    r = await http.post(f"{A}/brands", json={"name": ""})
    assert r.status_code == 422 and await count(db_session, rows) == 0
    r = await http.post(
        f"{A}/brands",
        json={"name": "Audit Brand", "slug": "audit-brand"},
        headers={"user-agent": CHROME},
    )
    assert r.status_code == 201, r.text
    assert await count(db_session, rows) == 1
    found = (await http.get(f"{A}/audit", params={"action": "brand.add"})).json()["items"][0]
    assert found["actor_user_id"] == str(admin_user.user.id)
    assert found["actor_name"] == admin_user.user.name
    assert found["device"] == "Chrome on Windows" and found["ip_area"]
    assert found["ip"] is None and found["entity_id"]
    hashed = (
        await db_session.execute(
            text(
                "SELECT ip, ip_hash, user_agent, request_id FROM audit_logs WHERE action = 'brand.add'"
            )
        )
    ).one()
    assert hashed.ip is None and hashed.user_agent is None
    assert len(hashed.ip_hash) == 64 and hashed.request_id


async def test_only_changes_are_kept_and_sensitive_values_are_masked(
    db_session: AsyncSession,
) -> None:
    row = await build_admin_service(db_session).record_audit(
        action="test.change",
        entity_type="user",
        before={"phone": "+8801712345678", "name": "Old", "city": "Dhaka", "password": "a"},
        after={"phone": "+8801812345699", "name": "New", "city": "Dhaka", "password": "b",
               "reason": "asked for it", "nid": "1234567890", "email": "a@example.com"},
        ip="203.0.113.9",
    )  # fmt: skip
    assert row.before == {"phone": "***78", "name": "Old", "password": "***"}
    assert row.after == {"phone": "***99", "name": "New", "password": "***",
                         "reason": "asked for it", "nid": "***", "email": "***"}  # fmt: skip
    assert row.reason == "asked for it" and row.ip is None and "203.0" not in str(row.ip_hash)
    assert device_of(None) is None


async def test_showing_a_masked_value_is_an_action_of_its_own(
    admin_user: LoggedIn, db_session: AsyncSession
) -> None:
    row = await build_admin_service(db_session).record_reveal(
        staff=acting(admin_user), entity_type="user", entity_id="x", field="phone", reason="call"
    )
    assert (row.action, row.after, row.reason) == ("data.reveal", {"field": "phone"}, "call")


async def test_filters_pages_and_the_csv_export(
    admin_user: LoggedIn, member: Member, db_session: AsyncSession
) -> None:
    http = admin_user.client
    audit = build_admin_service(db_session)
    for n in range(3):
        await audit.record_audit(
            action="test.page", entity_type="thing", entity_id=str(n),
            actor_user_id=admin_user.user.id, after={"note": "=HYPERLINK(1)"}, reason="=1+1",
        )  # fmt: skip
    mine = {"action": "test.page", "actor": str(admin_user.user.id), "entity_type": "thing"}
    first = (await http.get(f"{A}/audit", params={**mine, "limit": 2})).json()
    second = (await http.get(f"{A}/audit", params={**mine, "cursor": first["next_cursor"]})).json()
    assert len(first["items"]) == 2 and second["next_cursor"] is None
    # written in one transaction they share a time: every row once, whatever the order
    assert sorted(r["entity_id"] for r in first["items"] + second["items"]) == ["0", "1", "2"]
    assert (await http.get(f"{A}/audit", params={"from": "2001-01-01", "to": "2001-01-02"})).json()[
        "items"
    ] == []
    r = await http.get(f"{A}/audit/export.csv", params=mine)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert len(lines) == 4 and lines[0].startswith("time,who,role,action")
    assert ",'=1+1," in lines[1]  # no formula for a spreadsheet to run
    assert (
        await count(db_session, "SELECT count(*) FROM audit_logs WHERE action = 'audit.export'")
        == 1
    )
    support = await member(Role.SUPPORT)
    assert (await support.client.get(f"{A}/audit/export.csv")).status_code == 403


async def test_staff_sign_ins_are_recorded(
    member: Member, db_session: AsyncSession, new_client: Any
) -> None:
    who = await member(Role.SUPPORT)
    http: httpx.AsyncClient = new_client()
    try:
        r = await http.post(
            "/api/v1/auth/login", json={"identifier": who.user.phone, "password": "not-this-one"}
        )
        assert r.status_code >= 400
    finally:
        await http.aclose()
    assert (await who.client.post("/api/v1/auth/logout")).status_code == 200
    actions = [
        row.action
        for row in await db_session.execute(
            text("SELECT action FROM audit_logs WHERE actor_user_id = :u ORDER BY created_at"),
            {"u": who.user.id},
        )
    ]
    assert sorted(actions) == ["staff.sign_in", "staff.sign_in_failed", "staff.sign_out"]
    blank = "SELECT count(*) FROM audit_logs WHERE actor_user_id = :u AND ip_hash IS NULL"
    assert await count(db_session, blank, u=who.user.id) == 0
    assert (
        await count(
            db_session,
            "SELECT count(*) FROM staff_members WHERE user_id = :u AND last_sign_in_at IS NOT NULL",
            u=who.user.id,
        )
        == 1
    )


async def test_a_customer_signing_in_is_not_a_staff_event(
    customer_user: LoggedIn, db_session: AsyncSession
) -> None:
    mine = "SELECT count(*) FROM audit_logs WHERE actor_user_id = :u"
    assert await count(db_session, mine, u=customer_user.user.id) == 0


async def test_the_table_owner_may_still_move_audit_rows(db_session: AsyncSession) -> None:
    """The monthly partition jobs run as the owner; the application's role is refused
    (tests/test_db_roles.py)."""
    await build_admin_service(db_session).record_audit(action="test.owner", entity_type="x")
    try:
        await db_session.execute(text("DELETE FROM audit_logs WHERE action = 'test.owner'"))
    except DBAPIError as exc:  # pragma: no cover
        pytest.fail(str(exc))
