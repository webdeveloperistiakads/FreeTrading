"""The password of the test factories can never reach the development database."""

import ast
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from tests.factories import DEFAULT_PASSWORD, create_user, is_throwaway_database

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class DevelopmentDatabase:
    """A session that says it is on the development database. Nothing else may be asked of it."""

    async def scalar(self, *_: object) -> str:
        return "freya"


async def test_the_default_password_is_refused_on_the_development_database() -> None:
    assert get_settings().ENV == "development"
    with pytest.raises(RuntimeError, match="throwaway database"):
        await create_user(DevelopmentDatabase())  # type: ignore[arg-type]


async def test_it_still_works_on_the_test_database(db_session: AsyncSession) -> None:
    user = await create_user(db_session, password=DEFAULT_PASSWORD)
    assert user.password_hash


def test_which_databases_are_throwaway() -> None:
    for name in ("freya_test", "freya_scale", "freya_load", "freya_replica_rehearsal"):
        assert is_throwaway_database(name)
    for name in ("freya", "freya_staging", "freya_latest"):
        assert not is_throwaway_database(name)


def test_no_seed_or_account_script_imports_the_test_factories() -> None:
    checked = [*SCRIPTS.glob("seed*.py"), *SCRIPTS.glob("create_*.py")]
    assert len(checked) >= 4
    for path in checked:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("tests"), path.name
            elif isinstance(node, ast.Import):
                assert not any(a.name.startswith("tests") for a in node.names), path.name
