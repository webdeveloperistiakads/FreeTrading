"""Migration 0025 up, down and up again on a database holding staff of the old kind.

Needs a database superuser, as tests/test_db_roles.py does. Skipped otherwise.

Phase: admin 1
"""

import asyncio
import os
import subprocess  # nosec B404
import sys
import uuid
from pathlib import Path

import asyncpg
import pytest
from sqlalchemy.engine import make_url

from tests.test_db_roles import _superuser_url

BACKEND = Path(__file__).resolve().parents[1]
DATABASE = "freya_staff_migration_test"
# name, old roles, account status, minutes after the first
PEOPLE = (
    ("Test Admin", ("admin",), "active", 0),
    ("Gone Admin", ("admin",), "blocked", 1),
    ("First Real", ("admin",), "active", 2),
    ("Second Real", ("admin",), "active", 3),
    ("Help Person", ("support", "pharmacist"), "active", 4),
    ("Apa", ("pharmacist",), "blocked", 5),
    ("Just Buying", ("customer",), "active", 6),
)


async def _alembic(url: str, *args: str) -> None:
    env = {**os.environ, "DATABASE_URL": url, "DATABASE_MIGRATE_URL": url}
    done = await asyncio.to_thread(
        subprocess.run,  # noqa: S603
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr[-2000:]


async def _staff(conn: asyncpg.Connection) -> dict[str, tuple[str, str]]:
    rows = await conn.fetch(
        "SELECT u.name, m.role, m.status FROM staff_members m JOIN users u ON u.id = m.user_id"
    )
    return {r["name"]: (r["role"], r["status"]) for r in rows}


async def _old_roles(conn: asyncpg.Connection) -> list[tuple[str, str]]:
    rows = await conn.fetch(
        "SELECT u.name, r.role FROM user_roles r JOIN users u ON u.id = r.user_id ORDER BY 1, 2"
    )
    return [(r["name"], r["role"]) for r in rows]


async def test_staff_survive_the_migration_both_ways() -> None:
    admin = await _superuser_url()
    if admin is None:
        pytest.skip("no database superuser: the migration test needs one")
    parsed = make_url(admin)
    url = parsed.set(drivername="postgresql+asyncpg", database=DATABASE).render_as_string(
        hide_password=False
    )
    plain = parsed.set(drivername="postgresql", database=DATABASE).render_as_string(
        hide_password=False
    )
    server = await asyncpg.connect(admin)
    try:
        await server.execute(f'DROP DATABASE IF EXISTS "{DATABASE}" WITH (FORCE)')
        await server.execute(f'CREATE DATABASE "{DATABASE}" TEMPLATE template0')
        await _alembic(url, "upgrade", "0024")
        conn = await asyncpg.connect(plain)
        try:
            for name, roles, status, minute in PEOPLE:
                user = uuid.uuid4()
                await conn.execute(
                    "INSERT INTO users (id, name, status, created_at) VALUES "
                    "($1, $2, $3, now() - interval '1 day' + make_interval(mins => $4))",
                    user, name, status, minute,
                )  # fmt: skip
                for role in roles:
                    await conn.execute(
                        "INSERT INTO user_roles (user_id, role) VALUES ($1, $2)", user, role
                    )
            before = await _old_roles(conn)
        finally:
            await conn.close()

        for _ in range(2):  # up, down, up again
            await _alembic(url, "upgrade", "0025")
            conn = await asyncpg.connect(plain)
            try:
                assert await _staff(conn) == {
                    "Test Admin": ("co_admin", "active"),
                    "Gone Admin": ("co_admin", "disabled"),
                    "First Real": ("owner", "active"),
                    "Second Real": ("co_admin", "active"),
                    "Help Person": ("support", "active"),
                    "Apa": ("pharmacist", "disabled"),
                }
                assert await _old_roles(conn) == before
            finally:
                await conn.close()
            await _alembic(url, "downgrade", "0024")
            conn = await asyncpg.connect(plain)
            try:
                assert await conn.fetchval("SELECT to_regclass('public.staff_members')") is None
                assert await _old_roles(conn) == before
            finally:
                await conn.close()
    finally:
        await server.execute(f'DROP DATABASE IF EXISTS "{DATABASE}" WITH (FORCE)')
        await server.close()
