"""API tests for auth: success, 401, 403 and 422 for every endpoint.

Phase: 2
"""

from collections.abc import Callable, Iterator

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.google import GoogleIdentity, get_google_verifier
from app.integrations.google.fake import FakeGoogleVerifier
from conftest import LoggedIn
from tests.factories import (
    DEFAULT_PASSWORD,
    create_user,
    csrf_headers,
    last_code,
    next_phone,
)

API = "/api/v1/auth"
PHONE = "01712345678"
E164 = "+8801712345678"


async def signup_token(client: httpx.AsyncClient, outbox: list[tuple[str, str]]) -> str:
    await client.post(f"{API}/otp/request", json={"phone": PHONE, "purpose": "signup"})
    code = last_code(outbox, E164)
    verified = await client.post(
        f"{API}/otp/verify", json={"phone": PHONE, "code": code, "purpose": "signup"}
    )
    return str(verified.json()["signup_token"])


def signup_body(token: str, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "name": "Rafiq Hasan",
        "phone": PHONE,
        "marketing_sms": False,
        "accepted_terms": True,
        "signup_token": token,
    }
    body.update(overrides)
    return body


# --------------------------------------------------------------------------- otp request
async def test_otp_request_errors(
    db_client: httpx.AsyncClient,
    db_session: AsyncSession,
    sms_outbox: list[tuple[str, str]],
    clock: object,
) -> None:
    no_account = await db_client.post(
        f"{API}/otp/request", json={"phone": PHONE, "purpose": "login"}
    )
    assert no_account.status_code == 404 and no_account.json()["error"]["code"] == "no_account"

    await create_user(db_session, phone=E164)
    clock.advance(61)  # type: ignore[attr-defined]  # 60 seconds between tries for one phone
    taken = await db_client.post(f"{API}/otp/request", json={"phone": PHONE, "purpose": "signup"})
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "phone_taken"

    for bad in ({"phone": "12345", "purpose": "login"}, {"phone": PHONE, "purpose": "other"}, {}):
        assert (await db_client.post(f"{API}/otp/request", json=bad)).status_code == 422
    assert sms_outbox == []


async def test_otp_request_for_a_blocked_account_is_refused(
    db_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    await create_user(db_session, phone=E164, status="blocked")
    response = await db_client.post(f"{API}/otp/request", json={"phone": PHONE, "purpose": "login"})
    assert response.status_code == 403 and response.json()["error"]["code"] == "account_blocked"


async def test_reset_code_for_an_unknown_phone_looks_the_same_and_sends_nothing(
    db_client: httpx.AsyncClient, sms_outbox: list[tuple[str, str]]
) -> None:
    response = await db_client.post(f"{API}/password/forgot", json={"phone": PHONE})
    assert response.status_code == 200
    assert response.json() == {"ok": True, "expires_in_seconds": 300, "resend_after_seconds": 60}
    assert sms_outbox == []


# --------------------------------------------------------------------------- otp verify
async def test_otp_verify_errors(
    db_client: httpx.AsyncClient, db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    expired = await db_client.post(
        f"{API}/otp/verify", json={"phone": PHONE, "code": "123456", "purpose": "login"}
    )
    assert expired.status_code == 400 and expired.json()["error"]["code"] == "code_expired"

    reset = await db_client.post(
        f"{API}/otp/verify", json={"phone": PHONE, "code": "123456", "purpose": "reset_password"}
    )
    assert reset.status_code == 400 and reset.json()["error"]["code"] == "code_expired"

    for bad in (
        {"phone": PHONE, "code": "12345", "purpose": "login"},
        {"phone": PHONE, "code": "abcdef", "purpose": "login"},
        {"phone": "bad", "code": "123456", "purpose": "login"},
    ):
        assert (await db_client.post(f"{API}/otp/verify", json=bad)).status_code == 422


async def test_login_by_code_for_a_blocked_account_is_refused(
    db_client: httpx.AsyncClient, db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    user = await create_user(db_session, phone=E164)
    await db_client.post(f"{API}/otp/request", json={"phone": PHONE, "purpose": "login"})
    user.status = "blocked"
    await db_session.flush()
    code = last_code(sms_outbox, E164)
    response = await db_client.post(
        f"{API}/otp/verify", json={"phone": PHONE, "code": code, "purpose": "login"}
    )
    assert response.status_code == 403 and response.json()["error"]["code"] == "account_blocked"


async def test_dev_fixed_otp_is_used_when_set(
    db_client: httpx.AsyncClient, sms_outbox: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEV_FIXED_OTP", "654321")
    get_settings.cache_clear()
    try:
        await db_client.post(f"{API}/otp/request", json={"phone": PHONE, "purpose": "signup"})
        assert last_code(sms_outbox, E164) == "654321"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


# --------------------------------------------------------------------------- signup
async def test_signup_validation(
    db_client: httpx.AsyncClient, sms_outbox: list[tuple[str, str]]
) -> None:
    token = await signup_token(db_client, sms_outbox)
    bad_bodies = [
        signup_body(token, name="A"),
        signup_body(token, name="Rafiq 123"),
        signup_body(token, name="x" * 61),
        signup_body(token, accepted_terms=False),
        signup_body(token, password="short"),
        signup_body(token, email="not-an-email"),
        signup_body(token, phone="12345"),
    ]
    for body in bad_bodies:
        assert (await db_client.post(f"{API}/signup", json=body)).status_code == 422, body
    missing = signup_body(token)
    del missing["accepted_terms"]
    assert (await db_client.post(f"{API}/signup", json=missing)).status_code == 422


async def test_signup_accepts_bangla_names(
    db_client: httpx.AsyncClient, sms_outbox: list[tuple[str, str]]
) -> None:
    token = await signup_token(db_client, sms_outbox)
    response = await db_client.post(f"{API}/signup", json=signup_body(token, name="রফিক হাসান"))
    assert response.status_code == 201
    assert response.json()["user"]["name"] == "রফিক হাসান"


async def test_signup_token_rules(
    db_client: httpx.AsyncClient, db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    garbage = await db_client.post(f"{API}/signup", json=signup_body("not-a-real-token"))
    assert garbage.status_code == 400 and garbage.json()["error"]["code"] == "invalid_signup_token"

    token = await signup_token(db_client, sms_outbox)
    other_phone = await db_client.post(
        f"{API}/signup", json=signup_body(token, phone="01812345678")
    )
    assert other_phone.json()["error"]["code"] == "invalid_signup_token"

    ok = await db_client.post(f"{API}/signup", json=signup_body(token))
    assert ok.status_code == 201
    await db_client.post(f"{API}/logout", headers=csrf_headers(db_client))
    reused = await db_client.post(f"{API}/signup", json=signup_body(token))
    assert reused.status_code == 400 and reused.json()["error"]["code"] == "invalid_signup_token"


async def test_signup_with_an_email_that_is_taken(
    db_client: httpx.AsyncClient, db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    await create_user(db_session, email="taken@example.com")
    token = await signup_token(db_client, sms_outbox)
    response = await db_client.post(
        f"{API}/signup", json=signup_body(token, email="TAKEN@example.com")
    )
    assert response.status_code == 409 and response.json()["error"]["code"] == "email_taken"


# --------------------------------------------------------------------------- login
async def test_login_errors(db_client: httpx.AsyncClient, db_session: AsyncSession) -> None:
    unknown = await db_client.post(f"{API}/login", json={"identifier": PHONE, "password": "x"})
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "no_account"
    unknown_email = await db_client.post(
        f"{API}/login", json={"identifier": "nobody@example.com", "password": "x"}
    )
    assert unknown_email.json()["error"]["code"] == "no_account"

    await create_user(db_session, phone=E164)
    wrong = await db_client.post(
        f"{API}/login", json={"identifier": PHONE, "password": "nope-nope"}
    )
    assert wrong.status_code == 401 and wrong.json()["error"]["code"] == "wrong_password"

    code_only = await create_user(db_session, password=None)
    no_password = await db_client.post(
        f"{API}/login", json={"identifier": code_only.phone, "password": "whatever1"}
    )
    assert no_password.status_code == 400 and no_password.json()["error"]["code"] == "no_password"

    blocked = await create_user(db_session, status="blocked")
    forbidden = await db_client.post(
        f"{API}/login", json={"identifier": blocked.phone, "password": DEFAULT_PASSWORD}
    )
    assert forbidden.status_code == 403 and forbidden.json()["error"]["code"] == "account_blocked"

    for bad in ({"identifier": PHONE}, {"password": "x"}, {"identifier": "", "password": "x"}):
        assert (await db_client.post(f"{API}/login", json=bad)).status_code == 422


async def test_remember_me_off_makes_session_cookies(
    db_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    await create_user(db_session, phone=E164)
    remembered = await db_client.post(
        f"{API}/login", json={"identifier": PHONE, "password": DEFAULT_PASSWORD}
    )
    cookies = {c.split("=")[0]: c for c in remembered.headers.get_list("set-cookie")}
    assert "Max-Age=2592000" in cookies["freya_refresh"]  # 30 days
    assert "Max-Age=900" in cookies["freya_access"]  # 15 minutes
    assert "Path=/api/v1/auth" in cookies["freya_refresh"]
    assert "HttpOnly" in cookies["freya_refresh"] and "HttpOnly" in cookies["freya_access"]
    assert "HttpOnly" not in cookies["freya_csrf"]
    assert all("SameSite=lax" in c for c in cookies.values())
    assert all("Domain" not in c for c in cookies.values())  # localhost: host-only cookies

    await db_client.post(f"{API}/logout", headers=csrf_headers(db_client))
    forgetful = await db_client.post(
        f"{API}/login",
        json={"identifier": PHONE, "password": DEFAULT_PASSWORD, "remember_me": False},
    )
    cookies = {c.split("=")[0]: c for c in forgetful.headers.get_list("set-cookie")}
    assert "Max-Age" not in cookies["freya_refresh"]  # ends when the browser closes
    assert "Max-Age=900" in cookies["freya_access"]


async def test_cookie_domain_and_secure_come_from_settings(
    db_client: httpx.AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await create_user(db_session, phone=E164)
    monkeypatch.setenv("COOKIE_DOMAIN", "example.com")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    get_settings.cache_clear()
    try:
        response = await db_client.post(
            f"{API}/login", json={"identifier": PHONE, "password": DEFAULT_PASSWORD}
        )
        for cookie in response.headers.get_list("set-cookie"):
            assert "Domain=example.com" in cookie and "Secure" in cookie
        assert "strict-transport-security" in response.headers
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


# --------------------------------------------------------------------------- refresh, logout
async def test_refresh_errors(db_client: httpx.AsyncClient, db_session: AsyncSession) -> None:
    none = await db_client.post(f"{API}/refresh")
    assert none.status_code == 401 and none.json()["error"]["code"] == "not_logged_in"

    db_client.cookies.set("freya_refresh", "garbage", path="/api/v1/auth")
    bad = await db_client.post(f"{API}/refresh", headers={"X-CSRF-Token": "x"})
    assert bad.status_code == 403  # a refresh cookie without CSRF cookie and header

    db_client.cookies.set("freya_csrf", "x")
    bad = await db_client.post(f"{API}/refresh", headers={"X-CSRF-Token": "x"})
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "session_expired"
    assert any("freya_refresh=" in c for c in bad.headers.get_list("set-cookie"))  # cleared


async def test_refresh_for_a_blocked_account(
    customer_user: object, db_session: AsyncSession
) -> None:
    customer_user.user.status = "blocked"  # type: ignore[attr-defined]
    await db_session.flush()
    response = await customer_user.client.post(f"{API}/refresh")  # type: ignore[attr-defined]
    assert response.status_code == 403 and response.json()["error"]["code"] == "account_blocked"


async def test_logout_needs_a_session_and_logout_all_ends_every_device(
    db_client: httpx.AsyncClient,
    customer_user: object,
    new_client: Callable[[], httpx.AsyncClient],
) -> None:
    assert (await db_client.post(f"{API}/logout")).status_code == 401
    assert (await db_client.post(f"{API}/logout-all")).status_code == 401

    user = customer_user.user  # type: ignore[attr-defined]
    phone = new_client()
    await phone.post(f"{API}/login", json={"identifier": user.phone, "password": DEFAULT_PASSWORD})
    laptop = customer_user.client  # type: ignore[attr-defined]
    assert (await laptop.post(f"{API}/logout-all")).status_code == 200
    assert (await laptop.get("/api/v1/me")).status_code == 401
    assert (await phone.get("/api/v1/me")).status_code == 401


# --------------------------------------------------------------------------- forgot password
async def test_forgot_and_reset_password(
    db_client: httpx.AsyncClient,
    db_session: AsyncSession,
    sms_outbox: list[tuple[str, str]],
    new_client: Callable[[], httpx.AsyncClient],
) -> None:
    user = await create_user(db_session, phone=E164)
    other_device = new_client()
    await other_device.post(
        f"{API}/login", json={"identifier": PHONE, "password": DEFAULT_PASSWORD}
    )

    forgot = await db_client.post(f"{API}/password/forgot", json={"phone": PHONE})
    assert forgot.status_code == 200
    code = last_code(sms_outbox, E164)

    bad = {"phone": PHONE, "code": code, "new_password": "short"}
    assert (await db_client.post(f"{API}/password/reset", json=bad)).status_code == 422
    wrong = await db_client.post(
        f"{API}/password/reset",
        json={
            "phone": PHONE,
            "code": "000000" if code != "000000" else "111111",
            "new_password": "brand-new-pass",
        },
    )
    assert wrong.status_code == 400 and wrong.json()["error"]["code"] == "wrong_code"

    ok = await db_client.post(
        f"{API}/password/reset",
        json={"phone": PHONE, "code": code, "new_password": "brand-new-pass"},
    )
    assert ok.status_code == 200 and ok.json()["user"]["id"] == str(user.id)
    assert (await db_client.get("/api/v1/me")).status_code == 200  # logged in
    assert (await other_device.get("/api/v1/me")).status_code == 401  # others are out

    await db_client.post(f"{API}/logout", headers=csrf_headers(db_client))
    old = await db_client.post(
        f"{API}/login", json={"identifier": PHONE, "password": DEFAULT_PASSWORD}
    )
    assert old.status_code == 401
    new = await db_client.post(
        f"{API}/login", json={"identifier": PHONE, "password": "brand-new-pass"}
    )
    assert new.status_code == 200


# --------------------------------------------------------------------------- csrf
async def test_csrf_endpoint_sets_the_cookie(db_client: httpx.AsyncClient) -> None:
    response = await db_client.get(f"{API}/csrf")
    assert response.status_code == 200
    assert response.json()["csrf_token"] == db_client.cookies.get("freya_csrf")


# --------------------------------------------------------------------------- google
@pytest.fixture
def google(
    db_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> Iterator[FakeGoogleVerifier]:
    fake = FakeGoogleVerifier(
        {
            "new": GoogleIdentity("sub-new", "new@gmail.com", True, "Nadia Rahman"),
            "link": GoogleIdentity("sub-link", "linked@example.com", True, "Linked"),
            "unverified": GoogleIdentity("sub-un", "linked@example.com", False, "Sneaky"),
            "noemail": GoogleIdentity("sub-ne", None, False, None),
        }
    )
    db_client.app.dependency_overrides[get_google_verifier] = lambda: fake  # type: ignore[attr-defined]
    monkeypatch.setenv("GOOGLE_ENABLED", "true")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-id")
    get_settings.cache_clear()
    yield fake
    monkeypatch.undo()
    get_settings.cache_clear()


async def test_google_is_off_by_default(db_client: httpx.AsyncClient) -> None:
    response = await db_client.post(f"{API}/google", json={"id_token": "x" * 20})
    assert response.status_code == 404 and response.json()["error"]["code"] == "google_disabled"


async def test_google_sign_in(
    db_client: httpx.AsyncClient, db_session: AsyncSession, google: FakeGoogleVerifier
) -> None:
    assert (await db_client.post(f"{API}/google", json={})).status_code == 422
    bad = await db_client.post(f"{API}/google", json={"id_token": "not-known-to-google"})
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "google_token_invalid"

    # A new person: an account without a phone. Checkout will ask for one.
    created = await db_client.post(f"{API}/google", json={"id_token": "new" * 4})
    assert created.status_code == 401  # the fake only knows the exact tokens
    google.identities["new" * 4] = google.identities["new"]
    created = await db_client.post(f"{API}/google", json={"id_token": "new" * 4})
    assert created.status_code == 200
    user = created.json()["user"]
    assert user["phone"] is None and user["phone_verified"] is False
    assert user["email"] == "new@gmail.com" and user["has_password"] is False
    await db_client.post(f"{API}/logout", headers=csrf_headers(db_client))

    # The same Google person again is the same account.
    again = await db_client.post(f"{API}/google", json={"id_token": "new" * 4})
    assert again.json()["user"]["id"] == user["id"]
    await db_client.post(f"{API}/logout", headers=csrf_headers(db_client))

    # A verified email links to the existing account with that email.
    existing = await create_user(db_session, email="linked@example.com")
    google.identities["link" * 4] = google.identities["link"]
    linked = await db_client.post(f"{API}/google", json={"id_token": "link" * 4})
    assert linked.json()["user"]["id"] == str(existing.id)
    await db_client.post(f"{API}/logout", headers=csrf_headers(db_client))

    # An unverified email never links: a separate account without that email.
    google.identities["unv" * 5] = google.identities["unverified"]
    unverified = await db_client.post(f"{API}/google", json={"id_token": "unv" * 5})
    assert unverified.json()["user"]["id"] != str(existing.id)
    assert unverified.json()["user"]["email"] is None
    await db_client.post(f"{API}/logout", headers=csrf_headers(db_client))

    google.identities["noe" * 5] = google.identities["noemail"]
    nameless = await db_client.post(f"{API}/google", json={"id_token": "noe" * 5})
    assert nameless.json()["user"]["name"] == "Freya customer"


async def test_google_blocked_account(
    db_client: httpx.AsyncClient, db_session: AsyncSession, google: FakeGoogleVerifier
) -> None:
    blocked = await create_user(db_session, email="linked@example.com", status="blocked")
    google.identities["link" * 4] = google.identities["link"]
    response = await db_client.post(f"{API}/google", json={"id_token": "link" * 4})
    assert response.status_code == 403
    assert blocked.google_sub == "sub-link"
    assert next_phone().startswith("+8801")


async def test_reset_code_can_be_checked_before_the_new_password_is_chosen(
    db_client: httpx.AsyncClient, db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    await create_user(db_session, phone=E164)
    await db_client.post(f"{API}/password/forgot", json={"phone": PHONE})
    code = last_code(sms_outbox, E164)
    wrong = "000000" if code != "000000" else "111111"

    bad = await db_client.post(
        f"{API}/otp/verify", json={"phone": PHONE, "code": wrong, "purpose": "reset_password"}
    )
    assert bad.status_code == 400 and bad.json()["error"]["details"]["attempts_left"] == 4

    good = await db_client.post(
        f"{API}/otp/verify", json={"phone": PHONE, "code": code, "purpose": "reset_password"}
    )
    assert good.status_code == 200 and good.json()["user"] is None
    assert "freya_access" not in db_client.cookies  # checking a reset code never logs in
    # The code still works for the reset itself, once.
    body = {"phone": PHONE, "code": code, "new_password": "brand-new-pass"}
    assert (await db_client.post(f"{API}/password/reset", json=body)).status_code == 200
    again = await db_client.post(
        f"{API}/password/reset", json=body, headers=csrf_headers(db_client)
    )
    assert again.json()["error"]["code"] == "code_expired"


async def test_an_ended_session_takes_its_cookies_away(
    customer_user: LoggedIn, db_session: AsyncSession
) -> None:
    await db_session.execute(
        text("UPDATE user_sessions SET revoked_at = now() WHERE user_id = :u"),
        {"u": customer_user.user.id},
    )
    db_session.expire_all()
    http = customer_user.client
    r = await http.get("/api/v1/me")
    assert r.status_code == 401 and r.json()["error"]["code"] == "session_expired"
    cleared = " ".join(r.headers.get_list("set-cookie"))
    for name in ("freya_access", "freya_refresh", "freya_csrf"):
        assert f'{name}=""' in cleared
    assert not http.cookies.get("freya_csrf")
