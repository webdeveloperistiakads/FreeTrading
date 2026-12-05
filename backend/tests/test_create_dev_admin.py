"""The script that makes or resets the one development admin. The prompt is faked."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import totp
from app.core.config import get_settings
from app.core.permissions import Role
from app.core.security import verify_password
from app.modules.admin.dependencies import build_staff_service
from app.modules.auth.models import UserSession
from scripts import create_dev_admin, dev_totp
from tests.factories import create_user, users_service
from tests.factories.seller import one

TYPED = "01712000888"
PHONE = "+8801712000888"


@pytest.fixture(autouse=True)
def secret_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Never the real file of this computer."""
    where = tmp_path / "dev-admin-totp.txt"
    for module in (create_dev_admin, dev_totp):
        monkeypatch.setattr(module, "SECRET_FILE", where)
    return where


@pytest.fixture(autouse=True)
def in_test_session(monkeypatch: pytest.MonkeyPatch, db_session: AsyncSession) -> None:
    @asynccontextmanager
    async def session() -> AsyncIterator[AsyncSession]:
        yield db_session
        await db_session.flush()

    monkeypatch.setattr(create_dev_admin, "task_session", session)


def read(where: Path) -> str:
    return where.read_text(encoding="utf-8").strip()


def type_at_the_prompt(monkeypatch: pytest.MonkeyPatch, phone: str, *passwords: str) -> None:
    answers: Iterator[str] = iter(passwords)
    monkeypatch.setattr("builtins.input", lambda _prompt: phone)
    monkeypatch.setattr(create_dev_admin.getpass, "getpass", lambda _prompt: next(answers))


async def test_creates_then_resets_the_same_account(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # somebody else is the owner already (the owner's account can never be blocked)
    other = await create_user(db_session, roles=(Role.ADMIN,))
    await build_staff_service(db_session).make_owner(other.id)
    first, second = "first-made-up-words", "second-made-up-words"
    type_at_the_prompt(monkeypatch, TYPED, first, first)
    made = await create_dev_admin.run()
    user = await users_service(db_session).get_by_phone(PHONE)
    assert user is not None and user.role_names == ["admin"] and "Created" in made
    assert user.password_hash and verify_password(first, user.password_hash)

    user.status = "blocked"
    now = datetime.now(UTC)
    db_session.add(
        UserSession(
            user_id=user.id,
            refresh_token_hash="0" * 64,
            last_used_at=now,
            expires_at=now + timedelta(days=1),
        )
    )
    await db_session.flush()
    type_at_the_prompt(monkeypatch, TYPED, second, second)
    reset = await create_dev_admin.run()
    again = await users_service(db_session).get_by_phone(PHONE)
    assert again is not None and again.id == user.id and "Reset" in reset
    assert again.status == "active"
    assert again.password_hash and verify_password(second, again.password_hash)
    live = await one(
        db_session,
        "SELECT count(*) FROM user_sessions WHERE user_id = :u AND revoked_at IS NULL",
        u=user.id,
    )
    assert live == 0
    output = capsys.readouterr()
    for shown in (made, reset, output.out, output.err):
        assert first not in shown and second not in shown


async def test_the_first_development_admin_is_the_owner_and_can_be_reset(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    type_at_the_prompt(monkeypatch, TYPED, "first-made-up-words", "first-made-up-words")
    assert "(the owner)" in await create_dev_admin.run()
    type_at_the_prompt(monkeypatch, TYPED, "second-made-up-words", "second-made-up-words")
    reset = await create_dev_admin.run()
    assert "Reset" in reset and "(the owner)" in reset
    owners = await one(db_session, "SELECT count(*) FROM staff_members WHERE role = 'owner'")
    assert owners == 1


async def test_the_owner_comes_with_two_factor_set_up(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch, secret_file: Path
) -> None:
    password = "first-made-up-words"
    type_at_the_prompt(monkeypatch, TYPED, password, password)
    said = await create_dev_admin.run()
    secret = read(secret_file)
    assert secret in said and "otpauth://totp/" in said and password not in said
    row = (
        await db_session.execute(
            text(
                "SELECT role, status, totp_secret_enc, totp_confirmed_at, must_set_up_2fa "
                "FROM staff_members"
            )
        )
    ).one()
    assert (row.role, row.status, row.must_set_up_2fa) == ("owner", "active", False)
    assert secret not in row.totp_secret_enc and row.totp_confirmed_at is not None
    assert totp.decrypt_secret(row.totp_secret_enc) == secret
    codes = await one(db_session, "SELECT count(*) FROM staff_recovery_codes")
    assert codes == 10
    assert dev_totp.current()[:6].isdigit()
    monkeypatch.setattr(get_settings(), "ENV", "production")
    with pytest.raises(SystemExit, match="development"):
        dev_totp.current()


@pytest.mark.parametrize(
    ("passwords", "message"),
    [
        (("x" * 11,), "12 to 128"),
        (("password1234",), "too common"),
        (("first-made-up-words", "second-made-up-words"), "not the same"),
    ],
)
async def test_refuses_a_weak_or_mistyped_password(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    passwords: tuple[str, ...],
    message: str,
) -> None:
    type_at_the_prompt(monkeypatch, TYPED, *passwords)
    with pytest.raises(create_dev_admin.Refusal, match=message):
        await create_dev_admin.run()
    assert await users_service(db_session).get_by_phone(PHONE) is None


async def test_refuses_an_account_that_is_not_an_admin(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    person = await create_user(db_session, phone=PHONE)
    before = person.password_hash
    type_at_the_prompt(monkeypatch, TYPED)
    with pytest.raises(create_dev_admin.Refusal, match="not an admin"):
        await create_dev_admin.run()
    assert person.password_hash == before


@pytest.mark.parametrize("env", ["staging", "production"])
async def test_refuses_outside_development_before_it_asks(
    monkeypatch: pytest.MonkeyPatch, env: str
) -> None:
    monkeypatch.setattr(get_settings(), "ENV", env)
    monkeypatch.setattr("builtins.input", lambda _prompt: pytest.fail("it asked"))
    with pytest.raises(create_dev_admin.Refusal, match="only runs when ENV is development"):
        await create_dev_admin.run()


def test_refuses_anything_on_the_command_line(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(create_dev_admin.sys, "argv", ["create_dev_admin", "--password", "x"])
    with pytest.raises(create_dev_admin.Refusal, match="takes no arguments"):
        create_dev_admin.main()
