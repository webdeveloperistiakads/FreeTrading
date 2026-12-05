"""Admin phase 2: two step sign in, the authenticator setup, lockout, sessions and step-up.

Phase: admin 2
"""

import uuid
from typing import Any

import httpx
import pytest
from fastapi.routing import iter_route_contexts
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import totp
from app.core.config import get_settings
from app.core.permissions import Role
from app.integrations.sms.fake import FakeSmsProvider
from app.main import app
from app.modules.admin import staff_auth_service
from app.modules.admin.staff_dependencies import build_staff_auth_service
from tests.factories import DEFAULT_PASSWORD, create_user, csrf_headers
from tests.factories.front_door import cookie, go_live, names
from tests.factories.staff import put_cookie, staff_sign_in
from tests.factories.staff_flow import (
    REASON,
    A,
    Clock,
    S,
    at,
    code,
    outcome,
    password_step,
    person,
    scalar,
    sign_in,
    step_up,
    wrong_code,
)

V = "/api/v1"
FAILED = (401, "sign_in_failed")
__all__ = ["at"]


# ------------------------------------------------------------------ two steps
async def test_password_then_code(new_client: Any, db_session: AsyncSession, at: Clock) -> None:
    who = await person(db_session)
    http: httpx.AsyncClient = new_client()
    r = await password_step(http, who.email)
    assert r.json() == {"next": "code"}
    half = cookie(http, "freya_staff")
    assert outcome(await http.get(f"{A}/me")) == (404, "not_found")  # half way is nowhere
    assert outcome(await http.post(f"{S}/auth/code", json={"code": wrong_code(who.secret)})) == (
        401,
        "wrong_code",
    )
    r = await http.post(f"{S}/auth/code", json={"code": code(who.secret)})
    assert r.status_code == 200 and r.json() == {"signed_in": True, "recovery_codes": None}
    full = cookie(http, "freya_staff")
    assert full and full != half  # a new session at every step
    assert (await http.get(f"{A}/me")).json()["two_factor"] is True
    stored = await scalar(
        db_session, "SELECT count(*) FROM staff_sessions WHERE token_hash = :t", t=full
    )
    assert stored == 0  # only the hash is kept
    # the same code does not open a second session
    other: httpx.AsyncClient = new_client()
    await password_step(other, who.phone)
    used = await other.post(f"{S}/auth/code", json={"code": code(who.secret)})
    assert outcome(used) == (401, "wrong_code")
    at.advance(seconds=31)
    assert (await other.post(f"{S}/auth/code", json={"code": code(who.secret)})).status_code == 200


async def test_the_cookie_stays_in_the_staff_addresses(
    db_client: httpx.AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "COOKIE_SECURE", True)
    who = await person(db_session)
    r = await password_step(db_client, who.email)
    cookies = [c.lower() for c in r.headers.get_list("set-cookie") if c.startswith("freya_staff=")]
    paths = {c.split("path=")[1].split(";")[0] for c in cookies}
    row = await names(db_session)
    assert paths == {f"/{row.admin_path}", f"/{row.api_prefix}"}  # never a shop page
    for line in cookies:
        assert "httponly" in line and "samesite=strict" in line and "secure" in line
    assert "token" not in r.text


async def test_a_change_without_the_csrf_header_is_refused(
    db_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    who = await person(db_session)
    await password_step(db_client, who.email)
    await db_client.post(f"{S}/auth/code", json={"code": code(who.secret)})
    assert (await db_client.get(f"{A}/me")).status_code == 200
    del db_client.headers["X-CSRF-Token"]
    r = await db_client.post(f"{A}/sessions/end-all", json={})
    assert outcome(r) == (403, "csrf_failed")


async def test_a_dead_customer_login_in_the_same_browser_leaves_staff_alone(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    who = await person(db_session)
    http = await sign_in(new_client, who, at)
    gone = await http.post(f"{V}/auth/refresh")  # no customer login here: cookies are cleared
    assert gone.status_code == 401
    assert (await http.post(f"{A}/sessions/end-all", json={})).status_code == 200


# ------------------------------------------------------------------ setting up the app
async def test_staff_without_the_app_may_only_set_it_up(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    who = await person(db_session, Role.ADMIN, ready=False)
    http: httpx.AsyncClient = new_client()
    assert (await password_step(http, who.email)).json() == {"next": "enrol"}
    for url in (f"{A}/me", f"{A}/orders", f"{A}/sessions", "/health/deep"):
        assert outcome(await http.get(url)) == (404, "not_found"), url
    assert outcome(await http.post(f"{S}/auth/code", json={"code": "123456"})) == (
        401,
        "not_logged_in",
    )
    setup = (await http.post(f"{S}/auth/enrol/start")).json()
    secret = setup["secret"]
    assert setup["otpauth_uri"].startswith("otpauth://totp/") and secret in setup["otpauth_uri"]
    assert setup["qr_image"].startswith("data:image/svg+xml;base64,")
    kept = await scalar(
        db_session, "SELECT totp_secret_enc FROM staff_members WHERE user_id = :u", u=who.id
    )
    assert secret not in kept and totp.decrypt_secret(kept) == secret
    bad = await http.post(f"{S}/auth/enrol/confirm", json={"code": wrong_code(secret)})
    assert outcome(bad) == (401, "wrong_code")
    done = (await http.post(f"{S}/auth/enrol/confirm", json={"code": code(secret)})).json()
    recovery = done["recovery_codes"]
    assert len(set(recovery)) == 10
    assert (await http.get(f"{A}/me")).json()["must_set_up_2fa"] is False
    plain = await scalar(
        db_session,
        "SELECT count(*) FROM staff_recovery_codes WHERE code_hash = ANY(:c)",
        c=recovery,
    )
    assert plain == 0

    # a recovery code takes the place of the app, once
    for expected in (200, 401):
        other: httpx.AsyncClient = new_client()
        assert (await password_step(other, who.email)).json() == {"next": "code"}
        r = await other.post(f"{S}/auth/code", json={"recovery_code": recovery[0].upper()})
        assert r.status_code == expected, r.text


# ------------------------------------------------------------------ nothing to learn
async def test_every_refusal_looks_like_a_wrong_password(
    new_client: Any, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    right = await person(db_session)
    disabled, invited, deleted, locked, blocked = [await person(db_session) for _ in range(5)]
    customer = await create_user(db_session, email="buyer@example.com")
    for who, change in (
        (disabled, "status = 'disabled'"),
        (invited, "status = 'invited'"),
        (deleted, "status = 'deleted'"),
        (locked, "locked_until = now() + interval '10 minutes'"),
    ):
        await scalar(
            db_session,
            f"UPDATE staff_members SET {change} WHERE user_id = :u RETURNING 1",  # noqa: S608
            u=who.id,
        )
    await scalar(
        db_session, "UPDATE users SET status='blocked' WHERE id=:u RETURNING 1", u=blocked.id
    )
    checked: list[str] = []
    real = staff_auth_service.verify_password_async

    async def counting(password: str, hashed: str) -> bool:
        checked.append(hashed)
        return await real(password, hashed)

    monkeypatch.setattr(staff_auth_service, "verify_password_async", counting)
    seen = []
    tries = [
        ("nobody@example.com", DEFAULT_PASSWORD),
        ("01700000000", DEFAULT_PASSWORD),
        (right.email, "not-the-password"),
        (str(customer.email), DEFAULT_PASSWORD),
        *((p.email, DEFAULT_PASSWORD) for p in (disabled, invited, deleted, locked, blocked)),
    ]
    db_session.expire_all()  # the rows were changed behind the session's back
    for identifier, password in tries:
        http: httpx.AsyncClient = new_client()
        r = await password_step(http, identifier, password)
        assert r.status_code == 401, f"{identifier}: {r.text}"
        error = r.json()["error"]
        error.pop("request_id")
        seen.append((r.status_code, error))
        assert "set-cookie" not in r.headers, identifier
    assert all(s == seen[0] for s in seen), seen
    assert (seen[0][0], seen[0][1]["code"]) == FAILED
    assert len(checked) == len(tries)  # the same slow check every time


# ------------------------------------------------------------------ lockout
async def test_five_wrong_passwords_lock_for_fifteen_minutes(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    who = await person(db_session)
    http: httpx.AsyncClient = new_client()
    for _ in range(4):
        assert outcome(await password_step(http, who.email, "wrong-one-here")) == FAILED
    assert (await password_step(http, who.email)).status_code == 200  # four are not five
    for _ in range(1):
        assert outcome(await password_step(http, who.email, "wrong-one-here")) == FAILED
    assert outcome(await password_step(http, who.email)) == FAILED  # locked, same words
    at.advance(minutes=14)
    assert outcome(await password_step(http, who.email)) == FAILED
    at.advance(minutes=2)
    assert (await password_step(http, who.email)).status_code == 200
    locked = await scalar(
        db_session,
        "SELECT count(*) FROM audit_logs WHERE action = 'staff.locked' AND actor_user_id = :u",
        u=who.id,
    )
    assert locked == 1


async def test_wrong_codes_count_toward_the_same_lock(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    who = await person(db_session)
    http: httpx.AsyncClient = new_client()
    await password_step(http, who.email, "wrong-one-here")
    await password_step(http, who.email, "wrong-one-here")
    await password_step(http, who.email)
    for expected in ((401, "wrong_code"), (401, "wrong_code")):
        r = await http.post(f"{S}/auth/code", json={"code": wrong_code(who.secret)})
        assert outcome(r) == expected
    fifth = await http.post(f"{S}/auth/code", json={"recovery_code": "aaaaa-aaaaa"})
    assert outcome(fifth) == FAILED
    r = await http.post(f"{S}/auth/code", json={"code": code(who.secret)})
    assert outcome(r) == (401, "not_logged_in")  # the half session is gone too
    assert outcome(await password_step(http, who.email)) == FAILED


async def test_tries_are_limited_per_account_and_recorded(
    new_client: Any, db_session: AsyncSession
) -> None:
    http: httpx.AsyncClient = new_client()
    last = None
    for _ in range(staff_auth_service.PER_ACCOUNT + 1):
        last = await password_step(http, "ghost@example.com")
    assert last is not None and outcome(last) == (429, "rate_limited")
    rows = (
        await scalar(
            db_session,
            "SELECT count(*) FROM staff_sign_in_attempts WHERE result = 'unknown' AND user_id IS NULL",
        ),
        await scalar(
            db_session, "SELECT count(*) FROM staff_sign_in_attempts WHERE result = 'rate_limited'"
        ),
    )
    assert rows == (staff_auth_service.PER_ACCOUNT, 1)
    kept = await scalar(db_session, "SELECT min(length(ip_hash)) FROM staff_sign_in_attempts")
    assert kept == 64


async def test_old_attempts_are_removed_after_180_days(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    http: httpx.AsyncClient = new_client()
    await password_step(http, "ghost@example.com")
    at.advance(days=179)
    service = build_staff_auth_service(db_session)
    await service.clean_up()
    count = "SELECT count(*) FROM staff_sign_in_attempts"
    assert await scalar(db_session, count) == 1
    at.advance(days=2)
    await service.clean_up()
    assert await scalar(db_session, count) == 0


# ------------------------------------------------------------------ the customers' door is shut
async def test_customer_sign_in_refuses_staff(new_client: Any, db_session: AsyncSession) -> None:
    who = await person(db_session)
    http: httpx.AsyncClient = new_client()
    r = await http.post(
        f"{V}/auth/login", json={"identifier": who.phone, "password": DEFAULT_PASSWORD}
    )
    assert outcome(r) == (401, "wrong_password") and "set-cookie" not in r.headers
    r = await http.post(f"{V}/auth/otp/request", json={"phone": who.phone, "purpose": "login"})
    assert outcome(r) == (404, "no_account")


@pytest.mark.parametrize("env", ["development", "staging", "production"])
async def test_the_fixed_development_code_never_opens_a_staff_account(
    new_client: Any, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch, env: str
) -> None:
    who = await person(db_session)
    monkeypatch.setattr(get_settings(), "DEV_FIXED_OTP", "123456")
    await go_live(db_session, monkeypatch, env)
    FakeSmsProvider.outbox.clear()
    http: httpx.AsyncClient = new_client()
    for purpose in ("login", "reset_password"):
        await http.post(f"{V}/auth/otp/request", json={"phone": who.phone, "purpose": purpose})
    r = await http.post(
        f"{V}/auth/otp/verify", json={"phone": who.phone, "code": "123456", "purpose": "login"}
    )
    assert r.status_code >= 400 and "set-cookie" not in r.headers
    r = await http.post(
        f"{V}/auth/password/reset",
        json={"phone": who.phone, "code": "123456", "new_password": "another-made-up-one"},
    )
    assert r.status_code >= 400 and "set-cookie" not in r.headers
    assert FakeSmsProvider.outbox == []
    await password_step(http, who.email)
    if code(who.secret) != "123456":
        r = await http.post(f"{S}/auth/code", json={"code": "123456"})
        assert outcome(r) == (401, "wrong_code")


async def test_an_old_customer_session_of_a_new_member_of_staff_dies(
    new_client: Any, db_session: AsyncSession
) -> None:
    user = await create_user(db_session)
    http: httpx.AsyncClient = new_client()
    await http.post(
        f"{V}/auth/login", json={"identifier": user.phone, "password": DEFAULT_PASSWORD}
    )
    assert (await http.get(f"{V}/me")).status_code == 200
    await scalar(
        db_session,
        "INSERT INTO user_roles (user_id, role) VALUES (:u, 'support') RETURNING 1",
        u=user.id,
    )
    await db_session.refresh(user, ["roles"])
    assert (await http.get(f"{V}/me")).status_code == 401
    http.headers.update(csrf_headers(http))
    assert (await http.post(f"{V}/auth/refresh")).status_code == 401


# ------------------------------------------------------------------ sessions
async def test_an_idle_session_ends_and_a_busy_one_ends_after_twelve_hours(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    who = await person(db_session)
    idle = await sign_in(new_client, who, at)
    at.advance(minutes=29)
    assert (await idle.get(f"{A}/me")).status_code == 200
    at.advance(minutes=29)
    assert (await idle.get(f"{A}/me")).status_code == 200  # use keeps it alive
    at.advance(minutes=31)
    assert outcome(await idle.get(f"{A}/me")) == (404, "not_found")

    busy = await sign_in(new_client, who, at)
    for _ in range(28):  # 11 hours 40 of work, every 25 minutes
        at.advance(minutes=25)
        assert (await busy.get(f"{A}/me")).status_code == 200
    at.advance(minutes=25)
    assert outcome(await busy.get(f"{A}/me")) == (404, "not_found")


async def test_a_sixth_session_ends_the_oldest(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    who = await person(db_session)
    clients = []
    for _ in range(5):
        clients.append(await sign_in(new_client, who, at))
    assert (await clients[0].get(f"{A}/me")).status_code == 200
    clients.append(await sign_in(new_client, who, at))
    answers = [(await c.get(f"{A}/me")).status_code for c in clients]
    assert answers == [404, 200, 200, 200, 200, 200]


async def test_sessions_are_listed_and_ended(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    boss = await person(db_session, Role.ADMIN, owner=True)
    help_ = await person(db_session)
    other = await person(db_session)
    owner = await sign_in(new_client, boss, at)
    one = await sign_in(new_client, help_, at)
    two = await sign_in(new_client, help_, at)
    third = await sign_in(new_client, other, at)

    mine = (await one.get(f"{A}/sessions")).json()
    assert len(mine) == 2 and sum(r["current"] for r in mine) == 1
    assert {r["user_id"] for r in mine} == {str(help_.id)}
    everybody = (await owner.get(f"{A}/sessions")).json()
    assert len(everybody) == 4
    assert len((await owner.get(f"{A}/sessions?mine=true")).json()) == 1
    theirs = next(r["id"] for r in everybody if r["user_id"] == str(other.id))
    r = await one.post(f"{A}/sessions/{theirs}/end")
    assert outcome(r) == (404, "session_not_found")  # somebody else's looks like nothing
    for body in ({"everyone": True}, {"staff_id": str(uuid.uuid4())}):
        assert (await one.post(f"{A}/sessions/end-all", json=body)).status_code == 403

    second = next(r["id"] for r in (await one.get(f"{A}/sessions")).json() if not r["current"])
    assert (await one.post(f"{A}/sessions/{second}/end")).status_code == 200
    assert (await two.get(f"{A}/me")).status_code == 404  # at once
    assert (await owner.post(f"{A}/sessions/{theirs}/end")).status_code == 200
    assert (await third.get(f"{A}/me")).status_code == 404
    assert (await one.post(f"{A}/sessions/end-all", json={})).json() == {"ended": 1}
    assert (await one.get(f"{A}/me")).status_code == 404
    assert (await owner.post(f"{A}/sessions/end-all", json={"everyone": True})).json()["ended"] == 1
    assert (await owner.get(f"{A}/me")).status_code == 404


async def test_signing_out_ends_the_session(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    who = await person(db_session)
    http = await sign_in(new_client, who, at)
    kept = cookie(http, "freya_staff")
    assert (await http.post(f"{S}/auth/sign-out")).status_code == 200
    assert (await http.post(f"{S}/auth/sign-out")).status_code in (200, 403)  # safe twice
    stolen: httpx.AsyncClient = new_client()
    put_cookie(stolen, str(kept))
    assert (await stolen.get(f"{A}/me")).status_code == 404
    actions = await scalar(
        db_session,
        "SELECT string_agg(action, ',' ORDER BY action) FROM audit_logs "
        "WHERE actor_user_id = :u AND ip_hash IS NOT NULL",
        u=who.id,
    )
    assert actions == "staff.sign_in,staff.sign_out"


async def test_only_the_owner_sets_the_session_limits(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    boss = await person(db_session, Role.ADMIN, owner=True)
    co = await person(db_session, Role.ADMIN)
    owner = await sign_in(new_client, boss, at)
    url = f"{A}/settings/sessions"
    assert (await owner.get(url)).json() == {"idle_minutes": 30, "absolute_hours": 12}
    good = {"idle_minutes": 10, "absolute_hours": 1, "reason": REASON}
    assert outcome(await owner.put(url, json=good)) == (403, "step_up_required")
    await step_up(owner, boss, at)
    for bad in ({"idle_minutes": 9}, {"idle_minutes": 121}, {"absolute_hours": 0},
                {"absolute_hours": 25}, {"reason": "no"}):  # fmt: skip
        assert (await owner.put(url, json={**good, **bad})).status_code == 422, bad
    await scalar(
        db_session,
        "INSERT INTO staff_permission_overrides (id, staff_id, permission_key, level) "
        "SELECT gen_random_uuid(), id, 'settings', 'approve' FROM staff_members "
        "WHERE user_id = :u RETURNING 1",
        u=co.id,
    )
    second = await sign_in(new_client, co, at)
    assert (await second.get(url)).status_code == 200  # reading was given
    await step_up(second, co, at)
    r = await second.put(url, json=good)
    assert (r.status_code, r.json()["error"]["details"]) == (403, {"permission": "team:approve"})
    assert (await owner.put(url, json=good)).json() == {"idle_minutes": 10, "absolute_hours": 1}
    short = await sign_in(new_client, co, at)
    at.advance(minutes=11)
    assert (await short.get(f"{A}/me")).status_code == 404
    assert (await second.get(f"{A}/me")).status_code == 200  # signed in before: as before


# ------------------------------------------------------------------ step-up
def dangerous() -> set[tuple[str, str]]:
    def asks(dependant: Any) -> bool:
        return any(getattr(d.call, "step_up", False) or asks(d) for d in dependant.dependencies)

    return {
        (method, context.path or "")
        for context in iter_route_contexts(app.routes)
        if getattr(context, "dependant", None) is not None and asks(context.dependant)
        for method in context.methods or ()
    }


def test_the_dangerous_actions_ask_for_a_fresh_code() -> None:
    team = f"{A}/team/{{staff_id}}"
    assert dangerous() == {
        ("POST", f"{A}/team"),
        ("POST", f"{A}/team/transfer/start"),
        ("POST", f"{A}/team/transfer/confirm"),
        ("POST", f"{team}/disable"),
        ("POST", f"{team}/enable"),
        ("POST", f"{team}/delete"),
        ("POST", f"{team}/reset-2fa"),
        ("POST", f"{team}/sign-out"),
        ("POST", f"{team}/role"),
        ("POST", f"{team}/resend-invite"),
        ("PUT", f"{A}/settings/sessions"),
        ("PUT", f"{A}/users/{{user_id}}/roles"),
        ("POST", f"{A}/payouts/run"),
        ("POST", f"{A}/sellers/{{seller_id}}/suspend"),
        ("POST", f"{A}/sellers/{{seller_id}}/reactivate"),
        ("POST", f"{A}/access/change-path"),
        ("PUT", f"{A}/access/allow-list"),
        ("POST", f"{A}/access/allow-list/entries"),
        ("POST", f"{A}/access/allow-list/entries/{{entry_id}}/remove"),
        ("PUT", f"{A}/access/session-limits"),
    }


async def test_without_a_fresh_code_every_one_of_them_waits(
    new_client: Any, db_session: AsyncSession
) -> None:
    boss = await person(db_session, Role.ADMIN, owner=True)
    http: httpx.AsyncClient = new_client()
    await staff_sign_in(db_session, http, boss.user, stepped_up=False)
    for method, path in sorted(dangerous()):
        url = path
        for name in ("staff_id", "user_id", "seller_id", "entry_id"):
            url = url.replace(f"{{{name}}}", str(uuid.uuid4()))
        r = await http.request(method, url, json={})
        assert outcome(r) == (403, "step_up_required"), f"{method} {path}: {r.text}"


async def test_a_step_up_lasts_ten_minutes_and_changes_the_token(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    boss = await person(db_session, Role.ADMIN, owner=True)
    http = await sign_in(new_client, boss, at)
    run = f"{A}/payouts/run"
    assert outcome(await http.post(run)) == (403, "step_up_required")
    at.advance(seconds=31)
    bad = await http.post(f"{A}/step-up", json={"code": wrong_code(boss.secret)})
    assert outcome(bad) == (401, "wrong_code")
    before = cookie(http, "freya_staff")
    r = await http.post(f"{A}/step-up", json={"code": code(boss.secret)})
    assert r.status_code == 200 and r.json()["valid_until"]
    after = cookie(http, "freya_staff")
    assert before != after
    old: httpx.AsyncClient = new_client()
    put_cookie(old, str(before))
    assert (await old.get(f"{A}/me")).status_code == 404
    again = await http.post(f"{A}/step-up", json={"code": code(boss.secret)})
    assert outcome(again) == (401, "wrong_code")  # that code is used up
    assert outcome(await http.post(run))[1] != "step_up_required"
    at.advance(minutes=9)
    assert outcome(await http.post(run))[1] != "step_up_required"
    at.advance(minutes=2)
    assert outcome(await http.post(run)) == (403, "step_up_required")


async def test_guessing_the_step_up_code_ends_the_session(
    new_client: Any, db_session: AsyncSession, at: Clock
) -> None:
    who = await person(db_session)
    http = await sign_in(new_client, who, at)
    for _ in range(4):
        r = await http.post(f"{A}/step-up", json={"code": wrong_code(who.secret)})
        assert outcome(r) == (401, "wrong_code")
    r = await http.post(f"{A}/step-up", json={"code": wrong_code(who.secret)})
    assert outcome(r) == FAILED
    assert (await http.get(f"{A}/me")).status_code == 404
