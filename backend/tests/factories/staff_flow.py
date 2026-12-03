"""The real two step staff sign in over HTTP, and a clock the tests can move.

Used by tests/test_staff_sign_in.py and tests/test_staff_team.py.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import clock, totp
from app.core.permissions import Role
from app.modules.admin.dependencies import build_staff_service
from app.modules.users.models import User
from tests.factories import DEFAULT_PASSWORD, create_user, csrf_headers
from tests.factories.staff import enrol

A = "/api/v1/admin"
S = "/api/v1/staff"
REASON = "A good reason for this"


class Clock:
    def __init__(self) -> None:
        self.now = clock.utcnow()

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **by: float) -> None:
        self.now += timedelta(**by)


@pytest.fixture
def at(monkeypatch: pytest.MonkeyPatch) -> Clock:
    moving = Clock()
    monkeypatch.setattr(clock, "utcnow", moving)
    return moving


def code(secret: str, offset: int = 0) -> str:
    return totp.code_at(secret, totp.step_of(clock.utcnow()) + offset)


def wrong_code(secret: str) -> str:
    near = {code(secret, o) for o in (-1, 0, 1)}
    return next(c for c in ("000000", "111111", "222222", "333333") if c not in near)


def outcome(r: httpx.Response) -> tuple[int, str | None]:
    error = r.json().get("error", {}) if r.status_code >= 400 else {}
    return r.status_code, error.get("code")


@dataclass
class Person:
    user: User
    secret: str
    id: uuid.UUID  # the account
    email: str
    phone: str
    name: str


async def person(
    session: AsyncSession, role: Role = Role.SUPPORT, *, owner: bool = False, ready: bool = True
) -> Person:
    """A member of staff; `ready`: with the authenticator app already set up."""
    n = uuid.uuid4().hex[:8]
    user = await create_user(
        session, roles=(role,), name="Staff Person", email=f"staff.{n}@example.com"
    )
    if owner:
        await build_staff_service(session).make_owner(user.id)
    secret = await enrol(session, user) if ready else ""
    await session.refresh(user)
    await session.refresh(user, ["roles"])
    return Person(user, secret, user.id, str(user.email), str(user.phone), user.name)


def csrf(http: httpx.AsyncClient) -> None:
    http.headers.update(csrf_headers(http))


async def password_step(
    http: httpx.AsyncClient, who: str, password: str = DEFAULT_PASSWORD
) -> httpx.Response:
    r = await http.post(f"{S}/auth/sign-in", json={"identifier": who, "password": password})
    if r.status_code == 200:
        csrf(http)
    return r


async def sign_in(new_client: Any, who: Person, at: Clock | None = None) -> httpx.AsyncClient:
    """Both steps. A code works once, so with a clock each sign in takes a new time step."""
    if at is not None:
        at.advance(seconds=31)
    http: httpx.AsyncClient = new_client()
    r = await password_step(http, who.email)
    assert r.status_code == 200 and r.json()["next"] == "code", r.text
    r = await http.post(f"{S}/auth/code", json={"code": code(who.secret)})
    assert r.status_code == 200, r.text
    return http


async def step_up(http: httpx.AsyncClient, who: Person, at: Clock) -> None:
    at.advance(seconds=31)
    r = await http.post(f"{A}/step-up", json={"code": code(who.secret)})
    assert r.status_code == 200, r.text


async def scalar(session: AsyncSession, sql: str, **values: Any) -> Any:
    return (await session.execute(text(sql), values)).scalar_one()
