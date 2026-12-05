"""The whole account story through the real HTTP endpoints, with cookies like a browser.

Sign up with a code, log in with a code, log in with a password, refresh rotation, theft of an
old refresh token, rate limits, guests and roles.
"""

from collections.abc import Callable

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import DEFAULT_PASSWORD, create_user, csrf_headers, last_code

PHONE = "01712345678"
E164 = "+8801712345678"
API = "/api/v1"


async def get_code(
    client: httpx.AsyncClient, outbox: list[tuple[str, str]], purpose: str, phone: str = PHONE
) -> str:
    response = await client.post(
        f"{API}/auth/otp/request", json={"phone": phone, "purpose": purpose}
    )
    assert response.status_code == 200, response.text
    return last_code(outbox, E164 if phone == PHONE else phone)


async def test_sign_up_with_a_code_then_log_in_with_a_code_and_with_a_password(
    db_client: httpx.AsyncClient, sms_outbox: list[tuple[str, str]], clock: object
) -> None:
    # 1. Ask for a signup code. The SMS has the exact agreed text and no link.
    code = await get_code(db_client, sms_outbox, "signup")
    assert (
        sms_outbox[-1][1]
        == f"Your Freya Trading code is {code}. It expires in 5 minutes. Never share it."
    )
    assert "http" not in sms_outbox[-1][1]

    # 2. Check the code: no login yet, just a signup token.
    verified = await db_client.post(
        f"{API}/auth/otp/verify", json={"phone": PHONE, "code": code, "purpose": "signup"}
    )
    assert verified.status_code == 200
    assert verified.json()["user"] is None
    token = verified.json()["signup_token"]
    assert "freya_access" not in db_client.cookies

    # 3. Create the account. We are logged in with all three cookies.
    created = await db_client.post(
        f"{API}/auth/signup",
        json={
            "name": "Rafiq Hasan",
            "phone": PHONE,
            "email": "Rafiq@Example.com",
            "password": "a-long-password",
            "marketing_sms": True,
            "accepted_terms": True,
            "signup_token": token,
        },
    )
    assert created.status_code == 201, created.text
    for cookie in ("freya_access", "freya_refresh", "freya_csrf"):
        assert db_client.cookies.get(cookie)
    me = (await db_client.get(f"{API}/me")).json()
    assert (me["name"], me["phone"], me["email"]) == ("Rafiq Hasan", E164, "rafiq@example.com")
    assert me["roles"] == ["customer"] and me["marketing_sms"] is True
    assert me["phone_verified"] is True and me["has_password"] is True
    assert me["theme_pref"] == "dark"

    # 4. Log out. The cookies go away and /me is closed.
    out = await db_client.post(f"{API}/auth/logout", headers=csrf_headers(db_client))
    assert out.status_code == 200
    assert (await db_client.get(f"{API}/me")).status_code == 401

    # 5. Log in with a code (the 60 second gap between sends has passed).
    clock.advance(61)  # type: ignore[attr-defined]
    code = await get_code(db_client, sms_outbox, "login")
    login = await db_client.post(
        f"{API}/auth/otp/verify", json={"phone": PHONE, "code": code, "purpose": "login"}
    )
    assert login.status_code == 200 and login.json()["user"]["phone"] == E164
    assert (await db_client.get(f"{API}/me")).status_code == 200
    await db_client.post(f"{API}/auth/logout", headers=csrf_headers(db_client))

    # 6. Log in with the password, by phone and by email.
    by_phone = await db_client.post(
        f"{API}/auth/login", json={"identifier": PHONE, "password": "a-long-password"}
    )
    assert by_phone.status_code == 200
    await db_client.post(f"{API}/auth/logout", headers=csrf_headers(db_client))
    by_email = await db_client.post(
        f"{API}/auth/login", json={"identifier": "rafiq@example.com", "password": "a-long-password"}
    )
    assert by_email.status_code == 200
    assert (await db_client.get(f"{API}/me")).json()["phone"] == E164


async def test_a_used_code_does_not_work_twice(
    db_client: httpx.AsyncClient, sms_outbox: list[tuple[str, str]]
) -> None:
    code = await get_code(db_client, sms_outbox, "signup")
    body = {"phone": PHONE, "code": code, "purpose": "signup"}
    assert (await db_client.post(f"{API}/auth/otp/verify", json=body)).status_code == 200
    again = await db_client.post(f"{API}/auth/otp/verify", json=body)
    assert again.status_code == 400 and again.json()["error"]["code"] == "code_expired"


async def test_refresh_rotates_the_cookie_and_the_old_one_is_dead(
    customer_user: object, new_client: Callable[[], httpx.AsyncClient], db_session: AsyncSession
) -> None:
    device_a = customer_user.client  # type: ignore[attr-defined]
    first = device_a.cookies.get("freya_refresh")
    refreshed = await device_a.post(f"{API}/auth/refresh")
    assert refreshed.status_code == 200
    second = device_a.cookies.get("freya_refresh")
    assert second and second != first
    assert (await device_a.get(f"{API}/me")).status_code == 200

    # Right after the rotation a second tab using the old cookie is told to retry, nothing is lost.
    tab = new_client()
    tab.cookies.set("freya_refresh", first, path="/api/v1/auth")
    tab.cookies.set("freya_csrf", "x")
    race = await tab.post(f"{API}/auth/refresh")
    assert race.status_code == 409 and race.json()["error"]["code"] == "refresh_in_progress"
    assert (await device_a.get(f"{API}/me")).status_code == 200


async def test_reusing_an_old_refresh_token_logs_out_every_device(
    customer_user: object, new_client: Callable[[], httpx.AsyncClient], db_session: AsyncSession
) -> None:
    user = customer_user.user  # type: ignore[attr-defined]
    device_a = customer_user.client  # type: ignore[attr-defined]
    device_b = new_client()
    assert (
        await device_b.post(
            f"{API}/auth/login", json={"identifier": user.phone, "password": DEFAULT_PASSWORD}
        )
    ).status_code == 200

    stolen = device_a.cookies.get("freya_refresh")
    assert (await device_a.post(f"{API}/auth/refresh")).status_code == 200  # the owner refreshes
    # The refresh happened a while ago.
    await db_session.execute(
        text(
            "UPDATE user_sessions SET revoked_at = revoked_at - interval '1 minute' "
            "WHERE revoke_reason = 'rotated'"
        )
    )

    thief = new_client()
    thief.cookies.set("freya_refresh", stolen, path="/api/v1/auth")
    thief.cookies.set("freya_csrf", "x")
    replay = await thief.post(f"{API}/auth/refresh")
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "session_revoked"

    # Every device of that person is out: the owner's, and the other phone's.
    for device in (device_a, device_b):
        closed = await device.get(f"{API}/me")
        assert closed.status_code == 401
        assert closed.json()["error"]["code"] == "session_expired"
    again = await device_a.post(f"{API}/auth/refresh")
    assert again.status_code == 401


async def test_otp_request_limits(
    db_client: httpx.AsyncClient, sms_outbox: list[tuple[str, str]], clock: object
) -> None:
    advance = clock.advance  # type: ignore[attr-defined]
    body = {"phone": PHONE, "purpose": "reset_password"}
    first = await db_client.post(f"{API}/auth/otp/request", json=body)
    assert first.status_code == 200
    # At least 60 seconds between two sends to the same phone.
    soon = await db_client.post(f"{API}/auth/otp/request", json=body)
    assert soon.status_code == 429
    assert soon.json()["error"]["code"] == "rate_limited"
    assert 1 <= int(soon.headers["retry-after"]) <= 60
    advance(61)
    assert (await db_client.post(f"{API}/auth/otp/request", json=body)).status_code == 200
    advance(61)
    assert (await db_client.post(f"{API}/auth/otp/request", json=body)).status_code == 200
    # No more than 3 per phone in 15 minutes.
    advance(61)
    fourth = await db_client.post(f"{API}/auth/otp/request", json=body)
    assert fourth.status_code == 429 and "retry-after" in fourth.headers


async def test_otp_request_limit_per_ip(
    db_client: httpx.AsyncClient, sms_outbox: list[tuple[str, str]]
) -> None:
    for i in range(20):
        ok = await db_client.post(
            f"{API}/auth/otp/request",
            json={"phone": f"0171000{i:04d}", "purpose": "reset_password"},
        )
        assert ok.status_code == 200
    one_more = await db_client.post(
        f"{API}/auth/otp/request", json={"phone": "01719999999", "purpose": "reset_password"}
    )
    assert one_more.status_code == 429


async def test_five_wrong_codes_block_the_phone_for_ten_minutes(
    db_client: httpx.AsyncClient, db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    user = await create_user(db_session, phone=E164)
    code = await get_code(db_client, sms_outbox, "login")
    wrong = "000000" if code != "000000" else "111111"
    body = {"phone": PHONE, "code": wrong, "purpose": "login"}
    for left in (4, 3, 2, 1):
        response = await db_client.post(f"{API}/auth/otp/verify", json=body)
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "wrong_code"
        assert response.json()["error"]["details"]["attempts_left"] == left
    fifth = await db_client.post(f"{API}/auth/otp/verify", json=body)
    assert fifth.status_code == 429
    assert fifth.json()["error"]["code"] == "too_many_tries"
    assert fifth.json()["error"]["message"] == "Too many tries. Please wait 10 minutes."
    # The code is gone and even the right one is refused while blocked.
    right = await db_client.post(
        f"{API}/auth/otp/verify", json={"phone": PHONE, "code": code, "purpose": "login"}
    )
    assert right.status_code == 429
    new_request = await db_client.post(
        f"{API}/auth/otp/request", json={"phone": PHONE, "purpose": "login"}
    )
    assert new_request.status_code == 429
    assert user.id is not None


async def test_password_login_is_limited_to_five_tries(
    db_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    await create_user(db_session, phone=E164)
    body = {"identifier": PHONE, "password": "wrong-password"}
    for _ in range(5):
        response = await db_client.post(f"{API}/auth/login", json=body)
        assert response.status_code == 401
        assert response.json()["error"]["message"] == (
            "Wrong password. Try again or log in with a code."
        )
    sixth = await db_client.post(f"{API}/auth/login", json=body)
    assert sixth.status_code == 429 and "retry-after" in sixth.headers


async def test_guests_and_roles(
    db_client: httpx.AsyncClient, customer_user: object, admin_user: object
) -> None:
    # A guest gets 401 on /me.
    guest = await db_client.get(f"{API}/me")
    assert guest.status_code == 401 and guest.json()["error"]["code"] == "not_logged_in"
    # A customer login is nothing to the staff area; an admin's staff session gets in.
    customer = customer_user.client  # type: ignore[attr-defined]
    forbidden = await customer.get(f"{API}/admin/ping")
    assert forbidden.status_code == 404 and forbidden.json()["error"]["code"] == "not_found"
    admin = admin_user.client  # type: ignore[attr-defined]
    assert (await admin.get(f"{API}/admin/ping")).json()["status"] == "ok"


@pytest.mark.parametrize(
    ("path", "answer"),
    [("/me", 401), ("/me/addresses", 401), ("/me/sessions", 401), ("/admin/ping", 404)],
)
async def test_protected_routes_need_a_login(
    db_client: httpx.AsyncClient, path: str, answer: int
) -> None:
    # the admin's routes are not there at all for a stranger
    assert (await db_client.get(f"{API}{path}")).status_code == answer
