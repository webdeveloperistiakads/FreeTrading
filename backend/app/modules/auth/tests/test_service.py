"""Business rule tests for auth (service level, with fake Redis and the test database).

Phase: 2
"""

import uuid
from datetime import UTC, datetime, timedelta

import fakeredis
import pytest
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.redis import set_redis
from app.core.security import create_access_token
from app.modules.admin.dependencies import build_staff_service
from app.modules.auth.exceptions import (
    CodeExpired,
    NotLoggedIn,
    SessionEnded,
    SessionNotFound,
    TooManyTries,
    WrongCode,
)
from app.modules.auth.otp import OTP_TTL_SECONDS, OtpStore
from app.modules.auth.repository import AuthRepository
from app.modules.auth.service import AuthService, IssuedSession, RefreshFailure
from app.modules.users.exceptions import NoAccount, PhoneTaken
from tests.factories import create_user, users_service

PHONE = "+8801712345678"
UA = "pytest"


def make_service(session: AsyncSession) -> AuthService:
    return AuthService(
        AuthRepository(session), users_service(session), build_staff_service(session)
    )


async def login(service: AuthService, user_phone: str) -> IssuedSession:
    return await service.login(
        user_phone, "correct-horse-1", remember_me=True, ip="1.2.3.4", user_agent=UA
    )


# --------------------------------------------------------------------------- the code store
async def test_a_code_lives_five_minutes_and_works_once(
    fake_redis: fakeredis.FakeAsyncRedis,
) -> None:
    store = OtpStore()
    code = await store.issue("login", PHONE)
    assert 0 < await fake_redis.ttl(f"otp:login:{PHONE}") <= OTP_TTL_SECONDS == 300
    stored = await fake_redis.hgetall(f"otp:login:{PHONE}")
    assert code not in stored.values()  # only a hash is kept
    assert set(stored) == {"code_hash", "attempts", "created"}

    await store.check("login", PHONE, code)
    with pytest.raises(CodeExpired):
        await store.check("login", PHONE, code)


async def test_a_new_code_replaces_the_old_one(fake_redis: fakeredis.FakeAsyncRedis) -> None:
    store = OtpStore()
    first = await store.issue("login", PHONE)
    second = await store.issue("login", PHONE)
    if first != second:
        with pytest.raises(WrongCode):
            await store.check("login", PHONE, first)
    await store.check("login", PHONE, second)


async def test_codes_are_separate_per_purpose(fake_redis: fakeredis.FakeAsyncRedis) -> None:
    store = OtpStore()
    login_code = await store.issue("login", PHONE)
    with pytest.raises(CodeExpired):
        await store.check("signup", PHONE, login_code)


async def test_five_wrong_tries_delete_the_code_and_block(
    fake_redis: fakeredis.FakeAsyncRedis,
) -> None:
    store = OtpStore()
    code = await store.issue("login", PHONE)
    wrong = "999999" if code != "999999" else "888888"
    lefts = []
    for _ in range(4):
        with pytest.raises(WrongCode) as caught:
            await store.check("login", PHONE, wrong)
        lefts.append(caught.value.details["attempts_left"])
    assert lefts == [4, 3, 2, 1]
    with pytest.raises(TooManyTries) as blocked:
        await store.check("login", PHONE, wrong)
    assert blocked.value.status_code == 429
    assert blocked.value.message == "Too many tries. Please wait 10 minutes."
    assert not await fake_redis.exists(f"otp:login:{PHONE}")  # the code is gone
    assert 0 < await fake_redis.ttl(f"otp_block:{PHONE}") <= 600
    with pytest.raises(TooManyTries):
        await store.check("login", PHONE, code)
    with pytest.raises(TooManyTries):
        await store.ensure_not_blocked(PHONE)


async def test_redis_down_gives_a_clean_503() -> None:
    class Broken(fakeredis.FakeAsyncRedis):
        async def ttl(self, *args: object, **kwargs: object) -> int:
            raise RedisConnectionError("down")

        def pipeline(self, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
            raise RedisConnectionError("down")

        async def hgetall(self, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
            raise RedisConnectionError("down")

    set_redis(Broken(server=fakeredis.FakeServer(), decode_responses=True))
    store = OtpStore()
    for call in (
        store.ensure_not_blocked(PHONE),
        store.issue("login", PHONE),
        store.check("login", PHONE, "123456"),
    ):
        with pytest.raises(AppError) as caught:
            await call
        assert caught.value.status_code == 503


# --------------------------------------------------------------------------- request / verify
async def test_request_otp_publishes_one_event_after_the_checks(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]], clock: object
) -> None:
    from app.core import events
    from app.modules.auth.events import register_event_handlers

    register_event_handlers()
    service = make_service(db_session)
    user = await create_user(db_session, phone=PHONE)
    await service.request_otp(PHONE, "login", "9.9.9.9")
    assert len(sms_outbox) == 1 and sms_outbox[0][0] == PHONE
    assert events is not None and user.phone == PHONE

    with pytest.raises(NoAccount):
        await service.request_otp("+8801812345678", "login", "9.9.9.9")
    clock.advance(61)  # type: ignore[attr-defined]  # one send per phone per 60 seconds
    with pytest.raises(PhoneTaken):
        await service.request_otp(PHONE, "signup", "9.9.9.9")
    assert len(sms_outbox) == 1


async def test_a_phone_gets_at_most_five_codes_an_hour(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]], clock: object
) -> None:
    from app.modules.auth.events import register_event_handlers

    register_event_handlers()
    service = make_service(db_session)
    await create_user(db_session, phone=PHONE)
    for i in range(5):
        # 6 minutes apart, so the 15 minute limit of 3 is never the one that stops it
        await service.request_otp(PHONE, "login", f"9.9.9.{i}")
        clock.advance(6 * 60)  # type: ignore[attr-defined]
    with pytest.raises(AppError) as caught:
        await service.request_otp(PHONE, "login", "9.9.9.200")
    assert caught.value.status_code == 429 and len(sms_outbox) == 5
    assert caught.value.message == (
        "This number has asked for too many codes. Please try again in 30 minutes."
    )
    clock.advance(31 * 60)  # type: ignore[attr-defined]
    await service.request_otp(PHONE, "login", "9.9.9.200")
    assert len(sms_outbox) == 6


async def test_one_connection_cannot_ask_for_codes_for_many_numbers(
    db_session: AsyncSession, clock: object
) -> None:
    service = make_service(db_session)
    for i in range(20):
        await service.request_otp(f"+88017123450{i:02d}", "signup", "8.8.8.8")
    with pytest.raises(AppError) as caught:
        await service.request_otp("+8801712345099", "signup", "8.8.8.8")
    assert caught.value.status_code == 429
    assert caught.value.message.startswith("Too many codes were asked for from this connection.")


# --------------------------------------------------------------------------- sessions
async def test_authenticate_access_checks_the_session(db_session: AsyncSession) -> None:
    service = make_service(db_session)
    user = await create_user(db_session, phone=PHONE)
    issued = await login(service, PHONE)

    current = await service.authenticate_access(issued.access_token)
    assert current.id == user.id and current.session_id == issued.session_id
    assert current.roles == frozenset({"customer"}) and current.has_role("customer")

    await service.logout(refresh_token=issued.refresh_token, access_token=None)
    with pytest.raises(SessionEnded):
        await service.authenticate_access(issued.access_token)

    # A token for a session that belongs to somebody else is not accepted.
    other = await create_user(db_session)
    stolen = create_access_token(str(other.id), {"sid": str(issued.session_id)})
    with pytest.raises(SessionEnded):
        await service.authenticate_access(stolen)

    # A session that ran out of time.
    fresh = await login(service, PHONE)
    await db_session.execute(
        text("UPDATE user_sessions SET expires_at = now() - interval '1 second' WHERE id = :id"),
        {"id": fresh.session_id},
    )
    with pytest.raises(SessionEnded):
        await service.authenticate_access(fresh.access_token)

    # A deleted user.
    third = await login(service, PHONE)
    user.deleted_at = datetime.now(UTC)
    await db_session.flush()
    with pytest.raises(SessionEnded):
        await service.authenticate_access(third.access_token)


async def test_refresh_outcomes(db_session: AsyncSession) -> None:
    service = make_service(db_session)
    await create_user(db_session, phone=PHONE)

    unknown = await service.refresh("nope", ip=None, user_agent=None)
    assert unknown.failure is RefreshFailure.INVALID and unknown.session is None

    issued = await login(service, PHONE)
    first = await service.refresh(issued.refresh_token, ip="5.5.5.5", user_agent="New UA")
    assert first.session is not None and first.session.refresh_token != issued.refresh_token

    # Straight after: another tab (grace window). Later: theft.
    race = await service.refresh(issued.refresh_token, ip=None, user_agent=None)
    assert race.failure is RefreshFailure.RACE
    await db_session.execute(
        text(
            "UPDATE user_sessions SET revoked_at = now() - interval '1 minute' "
            "WHERE revoke_reason = 'rotated'"
        )
    )
    theft = await service.refresh(issued.refresh_token, ip=None, user_agent=None)
    assert theft.failure is RefreshFailure.REUSED
    with pytest.raises(SessionEnded):
        await service.authenticate_access(first.session.access_token)
    after = await service.refresh(first.session.refresh_token, ip=None, user_agent=None)
    assert after.failure is RefreshFailure.INVALID  # revoked for another reason: just log in again


async def test_refresh_keeps_the_login_time_and_the_remember_choice(
    db_session: AsyncSession,
) -> None:
    service = make_service(db_session)
    await create_user(db_session, phone=PHONE)
    issued = await service.login(
        PHONE, "correct-horse-1", remember_me=False, ip="1.1.1.1", user_agent=UA
    )
    sessions = AuthRepository(db_session)
    original = await sessions.get_session(issued.session_id)
    assert original is not None
    assert original.expires_at - original.created_at < timedelta(days=2)  # a short row

    refreshed = await service.refresh(issued.refresh_token, ip=None, user_agent=None)
    assert refreshed.session is not None and refreshed.session.remember_me is False
    new_row = await sessions.get_session(refreshed.session.session_id)
    assert new_row is not None and new_row.created_at == original.created_at
    assert new_row.user_agent == UA  # kept when the new request has none


async def test_refresh_fails_for_expired_deleted_and_blocked(db_session: AsyncSession) -> None:
    service = make_service(db_session)
    user = await create_user(db_session, phone=PHONE)

    expired = await login(service, PHONE)
    await db_session.execute(
        text("UPDATE user_sessions SET expires_at = now() - interval '1 second' WHERE id = :id"),
        {"id": expired.session_id},
    )
    assert (await service.refresh(expired.refresh_token, ip=None, user_agent=None)).failure is (
        RefreshFailure.INVALID
    )

    gone = await login(service, PHONE)
    user.deleted_at = datetime.now(UTC)
    await db_session.flush()
    assert (await service.refresh(gone.refresh_token, ip=None, user_agent=None)).failure is (
        RefreshFailure.INVALID
    )
    user.deleted_at = None
    user.status = "blocked"
    await db_session.flush()
    blocked = await service.refresh(gone.refresh_token, ip=None, user_agent=None)
    assert blocked.failure is RefreshFailure.BLOCKED


async def test_logout_by_access_token_and_errors(db_session: AsyncSession) -> None:
    service = make_service(db_session)
    await create_user(db_session, phone=PHONE)
    issued = await login(service, PHONE)

    with pytest.raises(NotLoggedIn):
        await service.logout(refresh_token=None, access_token=None)
    await service.logout(refresh_token="unknown", access_token="garbage")  # nothing to end: fine
    await service.logout(refresh_token=None, access_token=issued.access_token)
    with pytest.raises(SessionEnded):
        await service.authenticate_access(issued.access_token)
    await service.logout(refresh_token=issued.refresh_token, access_token=None)  # twice is fine


async def test_list_and_revoke_sessions(db_session: AsyncSession) -> None:
    service = make_service(db_session)
    user = await create_user(db_session, phone=PHONE)
    one = await login(service, PHONE)
    two = await login(service, PHONE)
    listed = await service.list_sessions(user.id, one.session_id)
    assert {s.id for s in listed} == {one.session_id, two.session_id}
    assert [s.is_current for s in listed if s.id == one.session_id] == [True]

    await service.revoke_session(user.id, two.session_id)
    with pytest.raises(SessionNotFound):
        await service.revoke_session(user.id, two.session_id)  # already ended
    with pytest.raises(SessionNotFound):
        await service.revoke_session(uuid.uuid4(), one.session_id)  # not theirs
    assert await service.revoke_other_sessions(user.id, one.session_id, "password_changed") == 0
    assert await service.logout_all(user.id) == 1


async def test_stale_sessions_are_deleted(db_session: AsyncSession) -> None:
    service = make_service(db_session)
    user = await create_user(db_session, phone=PHONE)
    keep = await login(service, PHONE)
    old_expired = await login(service, PHONE)
    old_revoked = await login(service, PHONE)
    await db_session.execute(
        text("UPDATE user_sessions SET expires_at = now() - interval '31 days' WHERE id = :id"),
        {"id": old_expired.session_id},
    )
    await db_session.execute(
        text("UPDATE user_sessions SET revoked_at = now() - interval '8 days' WHERE id = :id"),
        {"id": old_revoked.session_id},
    )
    assert await service.delete_stale_sessions() == 2
    assert [s.id for s in await service.list_sessions(user.id, keep.session_id)] == [
        keep.session_id
    ]
