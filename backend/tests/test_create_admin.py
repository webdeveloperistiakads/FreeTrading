"""The script that makes the first staff account."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_password
from scripts import create_admin
from tests.factories import create_user, users_service
from tests.factories.seller import one

PHONE = "01712000999"


@pytest.fixture(autouse=True)
def in_test_session(monkeypatch: pytest.MonkeyPatch, db_session: AsyncSession) -> None:
    @asynccontextmanager
    async def session() -> AsyncIterator[AsyncSession]:
        yield db_session
        await db_session.flush()

    monkeypatch.setattr(create_admin, "task_session", session)


async def test_new_account_then_another_role(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "made-up-test-phrase"
    monkeypatch.setenv("ADMIN_PASSWORD", secret)
    made = await create_admin.run(PHONE, "admin", "Owner", None)
    assert "Created" in made and "is the owner" in made  # the first admin while there is none
    user = await users_service(db_session).get_by_phone("+8801712000999")
    assert user is not None and user.role_names == ["admin"]
    assert user.password_hash and verify_password(secret, user.password_hash)
    assert "Added" in await create_admin.run(PHONE, "support", None, None)
    again = await users_service(db_session).get_by_phone("+8801712000999")
    assert again is not None and sorted(again.role_names) == ["admin", "support"]
    count = await one(db_session, "SELECT count(*) FROM audit_logs WHERE actor_role = 'script'")
    assert count == 3  # the account, the owner and the further role


async def test_an_existing_customer_keeps_the_password(db_session: AsyncSession) -> None:
    person = await create_user(db_session)
    assert person.phone is not None
    before = person.password_hash
    await create_admin.run(person.phone, "support", None, None)
    assert person.password_hash == before


async def test_refusals(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", "short")
    for args in (
        ("123", "admin", "X Y", None),
        (PHONE, "customer", "X Y", None),
        (PHONE, "admin", None, None),
        (PHONE, "admin", "X Y", None),
    ):
        with pytest.raises(SystemExit):
            await create_admin.run(*args)
    monkeypatch.delenv("ADMIN_PASSWORD")
    answers = iter(["a" * 9, "b" * 9])
    monkeypatch.setattr(create_admin.getpass, "getpass", lambda _prompt: next(answers))
    with pytest.raises(SystemExit):
        create_admin.ask_password()
    monkeypatch.setattr(create_admin.getpass, "getpass", lambda _prompt: "c" * 9)
    assert create_admin.ask_password() == "c" * 9
