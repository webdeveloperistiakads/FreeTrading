"""Many people logging in at once: nobody is refused, and password checking blocks nothing else.

What made logins answer 503: the password was checked on the event loop, so Redis answers were not
read in time; and two late answers switched Redis off for everybody for 5 seconds. How long 200
logins take depends on the computer, so it is measured by scripts/loadtest/login_storm.py instead.

Phase: D (logins under load)
"""

import ast
import asyncio
import re
import threading
import time
from pathlib import Path

import fakeredis
import httpx
import pytest
from fastapi import FastAPI
from redis.exceptions import TimeoutError as RedisTimeoutError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core import rate_limit, security
from app.core import redis as redis_module
from app.core.permissions import Role
from app.main import create_app
from app.modules.auth import service as auth_service
from app.modules.users import service as users_service
from app.modules.users.models import User
from app.modules.users.repository import UsersRepository

PASSWORD = "many-logins-password-1"  # noqa: S105 (a test)


async def make_accounts(maker: async_sessionmaker[AsyncSession], count: int) -> list[str]:
    hashed = security.hash_password(PASSWORD)  # one hash for all: only logging in is tested
    phones = [f"+880181{n:07d}" for n in range(count)]
    async with maker() as session:
        users = UsersRepository(session)
        for number, phone in enumerate(phones):
            user = User(name=f"Shopper {number}", phone=phone, password_hash=hashed)
            await users.add_user(user, [str(Role.CUSTOMER)])
        await session.commit()
    return phones


def visitor(app: FastAPI, number: int) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
        headers={"X-Forwarded-For": f"13.0.{number % 250}.1"},
    )


async def longest_stall(work: asyncio.Future[object]) -> float:
    """The longest the event loop took to come back to a 10 ms sleep while `work` ran."""
    longest = 0.0
    while not work.done():
        began = time.perf_counter()
        await asyncio.sleep(0.01)
        longest = max(longest, time.perf_counter() - began - 0.01)
    return longest


async def test_200_logins_at_once_all_succeed(app_db: async_sessionmaker[AsyncSession]) -> None:
    phones = await make_accounts(app_db, 200)
    app = create_app()
    clients = [visitor(app, n) for n in range(len(phones))]
    try:
        began = time.perf_counter()
        answers = await asyncio.gather(
            *(
                http.post("/api/v1/auth/login", json={"identifier": p, "password": PASSWORD})
                for http, p in zip(clients, phones, strict=True)
            )
        )
        print(f"RESULT 200 logins in one process: {time.perf_counter() - began:.2f}s")
    finally:
        await asyncio.gather(*(http.aclose() for http in clients))
    assert [r.status_code for r in answers] == [200] * len(phones)


async def test_checking_passwords_does_not_stop_the_event_loop() -> None:
    hashed = security.hash_password(PASSWORD)
    work = asyncio.gather(*(security.verify_password_async(PASSWORD, hashed) for _ in range(40)))
    stall = await longest_stall(work)
    assert await work == [True] * 40
    # on the event loop these 40 would stop it for a second or more
    assert stall < 0.3


async def test_hashing_runs_in_its_own_few_threads(monkeypatch: pytest.MonkeyPatch) -> None:
    used: set[str] = set()

    def slow(password: str, hashed: str) -> bool:
        used.add(threading.current_thread().name)
        time.sleep(0.01)
        return True

    monkeypatch.setattr(security, "verify_password", slow)
    await asyncio.gather(*(security.verify_password_async("a", "b") for _ in range(20)))
    assert 1 <= len(used) <= security.HASH_THREADS  # each takes 19 MiB: never one per login
    assert all(name.startswith("argon2") for name in used)


async def test_no_database_connection_is_held_while_the_password_is_checked(
    app_db: async_sessionmaker[AsyncSession],
    db_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    [phone] = await make_accounts(app_db, 1)
    held: list[int] = []

    async def check(password: str, hashed: str) -> bool:
        held.append(db_engine.pool.checkedout())  # type: ignore[attr-defined]
        return True

    monkeypatch.setattr(auth_service, "verify_password_async", check)
    async with visitor(create_app(), 1) as http:
        r = await http.post("/api/v1/auth/login", json={"identifier": phone, "password": "x" * 9})
    assert r.status_code == 200, r.text
    assert held == [0]


@pytest.mark.parametrize("path", ["signup", "change", "reset"])
async def test_no_database_connection_is_held_while_a_new_password_is_hashed(
    path: str,
    app_db: async_sessionmaker[AsyncSession],
    db_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    sms_outbox: list[tuple[str, str]],
) -> None:
    held: list[int] = []
    real_hash, real_verify = security.hash_password_async, security.verify_password_async

    async def hashing(password: str) -> str:
        held.append(db_engine.pool.checkedout())  # type: ignore[attr-defined]
        return await real_hash(password)

    async def verifying(password: str, hashed: str) -> bool:
        held.append(db_engine.pool.checkedout())  # type: ignore[attr-defined]
        return await real_verify(password, hashed)

    monkeypatch.setattr(auth_service, "hash_password_async", hashing)
    monkeypatch.setattr(users_service, "hash_password_async", hashing)
    new = "a-brand-new-password-2"
    phone = "+8801819000001"
    if path != "signup":
        [phone] = await make_accounts(app_db, 1)
    async with visitor(create_app(), 1) as http:
        if path == "signup":
            token = security.create_signup_token(phone)
            r = await http.post(
                "/api/v1/auth/signup",
                json={
                    "name": "New Shopper",
                    "phone": phone,
                    "password": new,
                    "signup_token": token,
                    "accepted_terms": True,
                },
            )
            assert r.status_code == 201, r.text
        elif path == "change":
            r = await http.post(
                "/api/v1/auth/login", json={"identifier": phone, "password": PASSWORD}
            )
            assert r.status_code == 200, r.text
            monkeypatch.setattr(users_service, "verify_password_async", verifying)
            r = await http.post(
                "/api/v1/me/password",
                json={"current_password": PASSWORD, "new_password": new},
                headers={"X-CSRF-Token": http.cookies["freya_csrf"]},
            )
            assert r.status_code == 200, r.text
        else:
            r = await http.post("/api/v1/auth/password/forgot", json={"phone": phone})
            assert r.status_code == 200, r.text
            code = re.findall(r"\b\d{6}\b", sms_outbox[-1][1])[0]
            r = await http.post(
                "/api/v1/auth/password/reset",
                json={"phone": phone, "code": code, "new_password": new},
            )
            assert r.status_code == 200, r.text
        assert held == ([0, 0] if path == "change" else [0])
    # and the new password was saved
    async with visitor(create_app(), 2) as other:
        r = await other.post("/api/v1/auth/login", json={"identifier": phone, "password": new})
        assert r.status_code == 200, r.text


def test_requests_never_hash_on_the_event_loop() -> None:
    app = Path(security.__file__).resolve().parents[1]
    blocking = {"hash_password", "verify_password"}
    broken = [
        f"{path.relative_to(app)}:{node.lineno} {alias.name}"
        for path in (app / "modules").rglob("*.py")
        if "tests" not in path.parts
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom) and node.module == "app.core.security"
        for alias in node.names
        if alias.name in blocking
    ]
    assert broken == [], "use the _async functions in requests"


async def test_slow_answers_do_not_switch_redis_off_while_others_are_answered() -> None:
    breaker = redis_module._Breaker()
    others_answered = asyncio.Event()

    async def late() -> None:
        await others_answered.wait()
        raise RedisTimeoutError("slow")

    async def fine() -> str:
        return "ok"

    waiting = [asyncio.ensure_future(breaker.run(late)) for _ in range(5)]
    await asyncio.sleep(0)  # they are all under way
    assert await breaker.run(fine) == "ok"
    others_answered.set()
    found = await asyncio.gather(*waiting, return_exceptions=True)
    assert all(isinstance(error, RedisTimeoutError) for error in found)
    assert await breaker.run(fine) == "ok"  # not paused


async def test_login_limits_wait_longer_for_redis(monkeypatch: pytest.MonkeyPatch) -> None:
    redis_module.set_redis(None)
    usual = redis_module.get_redis().connection_pool.connection_kwargs
    patient = redis_module.get_redis(patient=True).connection_pool.connection_kwargs
    assert usual["socket_timeout"] == redis_module.ANSWER_SECONDS
    assert patient["socket_timeout"] == redis_module.PATIENT_SECONDS
    assert patient["socket_connect_timeout"] == redis_module.PATIENT_SECONDS
    await redis_module.close_redis()

    asked: list[bool] = []
    fake = redis_module.get_redis

    def record(*, patient: bool = False) -> object:
        asked.append(patient)
        return fake(patient=patient)

    redis_module.set_redis(fakeredis.FakeAsyncRedis(decode_responses=True))
    monkeypatch.setattr(rate_limit, "get_redis", record)
    await rate_limit.limit("cart", 5, 60)
    await rate_limit.limit("login_id:x", 5, 60, fail_open=False)
    assert asked == [False, True]
