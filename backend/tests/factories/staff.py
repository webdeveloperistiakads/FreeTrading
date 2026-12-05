"""Staff in tests: an account with its authenticator app set up, and a client signed in as it.

Customers sign in through /auth/login; staff have their own server side sessions. `sign_in_as`
picks the right one. The real two step sign in is tested in tests/test_staff_sign_in.py.
"""

import uuid

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import clock, totp
from app.core.security import (
    STAFF_COOKIE,
    STAFF_CSRF_COOKIE,
    new_csrf_token,
)
from app.modules.admin.dependencies import build_staff_service
from app.modules.admin.staff_auth_service import Client
from app.modules.admin.staff_dependencies import build_staff_auth_service
from app.modules.admin.staff_service import staff_roles_of
from app.modules.users.models import User
from tests.factories import DEFAULT_PASSWORD
from tests.factories.front_door import cookie

HOST = "test.local"  # how the cookie jar names the test server "http://test"


async def enrol(session: AsyncSession, user: User) -> str:
    """Give a member of staff a confirmed authenticator app and return its secret."""
    staff = build_staff_service(session)
    row = await staff.member_row(user.id, staff_roles_of(user.role_names)[0])
    secret = totp.new_secret()
    row.totp_secret_enc = totp.encrypt_secret(secret)
    row.totp_confirmed_at = clock.utcnow()
    row.totp_last_step = None
    row.must_set_up_2fa = False
    await session.flush()
    return secret


def use_csrf(http: httpx.AsyncClient) -> None:
    http.headers["X-CSRF-Token"] = str(cookie(http, STAFF_CSRF_COOKIE))


def put_cookie(http: httpx.AsyncClient, token: str) -> None:
    """A session put straight into the jar. At path "/", so that it goes to whatever private
    address a test asks; the paths a browser is given are tested in test_staff_sign_in.py."""
    http.cookies.set(STAFF_COOKIE, token, domain=HOST, path="/")
    if cookie(http, STAFF_CSRF_COOKIE) is None:
        http.cookies.set(STAFF_CSRF_COOKIE, new_csrf_token(), domain=HOST, path="/")
    use_csrf(http)


async def staff_sign_in(
    session: AsyncSession, http: httpx.AsyncClient, user: User, *, stepped_up: bool = True
) -> uuid.UUID:
    """A full staff session on this client, without walking through the two steps. With
    `stepped_up` (the default) the dangerous actions are open too. Returns the session id."""
    await session.refresh(user)
    await session.refresh(user, ["roles"])
    row = await build_staff_service(session).member_row(user.id, staff_roles_of(user.role_names)[0])
    if row.totp_confirmed_at is None:
        await enrol(session, user)
    auth = build_staff_auth_service(session)
    made, token = await auth._new_session(user.id, "full", Client("127.0.0.1", "pytest"))
    if stepped_up:
        made.stepped_up_at = clock.utcnow()
    await session.flush()
    put_cookie(http, token)
    return made.id


async def sign_in_as(session: AsyncSession, http: httpx.AsyncClient, user: User) -> None:
    if staff_roles_of(user.role_names):
        await staff_sign_in(session, http, user)
        return
    response = await http.post(
        "/api/v1/auth/login", json={"identifier": user.phone, "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200, response.text
