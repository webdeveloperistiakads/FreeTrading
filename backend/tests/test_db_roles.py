"""The three database roles: what each may and may not do.

Needs a superuser to make throwaway roles and a throwaway database: LOCAL_PG_SUPERUSER_URL (set by
scripts.local_pg) or a test user that is a superuser (CI). Skipped otherwise. The real roles of
this computer are not touched.

Phase: D0
"""

import os
import secrets
import tempfile
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio
from sqlalchemy.engine import make_url

from app.core.staff_guards import AUDIT_GUARD, AUDIT_GUARD_TRIGGER
from app.modules.ledger.models import FORBID_FUNCTION, FORBID_TRIGGER
from conftest import _test_url
from scripts.db_roles import Roles, create_roles, grant_rights, scram_verifier
from scripts.env_file import read_values, set_values

DATABASE = "freya_roles_test"
ROLES = Roles("freyat_owner", "freyat_app", "freyat_readonly")


@dataclass
class World:
    admin_url: str
    passwords: dict[str, str]

    async def connect(self, role: str) -> asyncpg.Connection:
        parsed = make_url(self.admin_url)
        return await asyncpg.connect(
            user=role,
            password=self.passwords[role],
            host=parsed.host,
            port=parsed.port,
            database=DATABASE,
        )


async def _superuser_url() -> str | None:
    plain = make_url(_test_url()).set(drivername="postgresql", database="postgres")
    for url in (
        os.environ.get("LOCAL_PG_SUPERUSER_URL"),
        read_values().get("LOCAL_PG_SUPERUSER_URL"),
        plain.render_as_string(hide_password=False),
    ):
        if not url:
            continue
        try:
            conn = await asyncpg.connect(url, timeout=3)
        except (OSError, asyncpg.PostgresError, TimeoutError):
            continue
        try:
            if await conn.fetchval("SELECT rolsuper FROM pg_roles WHERE rolname = current_user"):
                return url
        finally:
            await conn.close()
    return None


async def _remove(admin_url: str) -> None:
    conn = await asyncpg.connect(admin_url)
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{DATABASE}" WITH (FORCE)')
        for role in (ROLES.app, ROLES.readonly, ROLES.owner):
            await conn.execute(f'DROP ROLE IF EXISTS "{role}"')
    finally:
        await conn.close()


@pytest_asyncio.fixture(scope="module", loop_scope="session")
async def world() -> AsyncIterator[World]:
    url = await _superuser_url()
    if url is None:
        pytest.skip("no database superuser: role tests need one")
    await _remove(url)
    passwords = {r: secrets.token_hex(12) for r in (ROLES.owner, ROLES.app, ROLES.readonly)}
    await create_roles(url, DATABASE, passwords, ROLES, owner_may_create_databases=False)
    made = World(url, passwords)
    owner = await made.connect(ROLES.owner)
    # the tables a migration would make, after the roles exist (default rights must cover them)
    await owner.execute("CREATE TABLE things (id serial PRIMARY KEY, name text)")
    await owner.execute("CREATE TABLE seller_ledger_entries (id serial PRIMARY KEY, amount int)")
    await owner.execute("CREATE TABLE alembic_version (version_num text)")
    await owner.close()
    # running the script again fixes the tables that must stay append only
    await create_roles(url, DATABASE, passwords, ROLES, owner_may_create_databases=False)
    yield made
    await _remove(url)


async def refused(conn: asyncpg.Connection, sql: str) -> bool:
    try:
        await conn.execute(sql)
    except (asyncpg.InsufficientPrivilegeError, asyncpg.ReadOnlySQLTransactionError):
        return True
    return False


async def test_the_app_reads_and_writes_rows_but_never_touches_tables(world: World) -> None:
    app = await world.connect(ROLES.app)
    try:
        await app.execute("INSERT INTO things (name) VALUES ('a')")
        await app.execute("UPDATE things SET name = 'b'")
        assert await app.fetchval("SELECT name FROM things") == "b"
        await app.execute("DELETE FROM things")
        for sql in (
            "DROP TABLE things",
            "TRUNCATE things",
            "ALTER TABLE things ADD COLUMN extra int",
            "CREATE TABLE other (id int)",
            "CREATE ROLE somebody",
            "UPDATE alembic_version SET version_num = 'x'",
            "INSERT INTO alembic_version VALUES ('x')",
        ):
            assert await refused(app, sql), sql
    finally:
        await app.close()


async def test_the_app_can_only_add_to_the_ledger(world: World) -> None:
    app = await world.connect(ROLES.app)
    try:
        await app.execute("INSERT INTO seller_ledger_entries (amount) VALUES (5)")
        for sql in (
            "UPDATE seller_ledger_entries SET amount = 6",
            "DELETE FROM seller_ledger_entries",
            "TRUNCATE seller_ledger_entries",
        ):
            assert await refused(app, sql), sql
    finally:
        await app.close()


async def test_the_ledger_trigger_holds_even_when_the_right_was_given_by_mistake(
    world: World,
) -> None:
    owner = await world.connect(ROLES.owner)
    try:
        await owner.execute(FORBID_FUNCTION)
        await owner.execute(
            "DROP TRIGGER IF EXISTS ledger_entries_are_final ON seller_ledger_entries"
        )
        await owner.execute(FORBID_TRIGGER)
        await owner.execute("INSERT INTO seller_ledger_entries (amount) VALUES (7)")
        await owner.execute(f"GRANT UPDATE, DELETE ON seller_ledger_entries TO {ROLES.app}")
        app = await world.connect(ROLES.app)
        try:
            for conn in (app, owner):
                for sql in (
                    "UPDATE seller_ledger_entries SET amount = 8",
                    "DELETE FROM seller_ledger_entries",
                ):
                    with pytest.raises(asyncpg.RaiseError, match="never changed or removed"):
                        await conn.execute(sql)
        finally:
            await app.close()
        assert (
            await owner.fetchval("SELECT count(*) FROM seller_ledger_entries WHERE amount = 8") == 0
        )
    finally:
        await owner.execute(f"REVOKE UPDATE, DELETE ON seller_ledger_entries FROM {ROLES.app}")
        await owner.close()


async def test_readonly_only_reads(world: World) -> None:
    reader = await world.connect(ROLES.readonly)
    try:
        await reader.fetch("SELECT * FROM things")
        assert await reader.fetchval("SHOW default_transaction_read_only") == "on"
        # even with read only switched off, the rights are missing
        await reader.execute("SET default_transaction_read_only = off")
        for sql in ("INSERT INTO things (name) VALUES ('x')", "DELETE FROM things"):
            assert await refused(reader, sql), sql
    finally:
        await reader.close()


async def test_only_the_three_roles_may_connect(world: World) -> None:
    conn = await asyncpg.connect(world.admin_url)
    try:
        allowed = await conn.fetchval(
            "SELECT has_database_privilege('public', $1, 'CONNECT')", DATABASE
        )
        assert allowed is False
    finally:
        await conn.close()


async def test_extensions_are_there(world: World) -> None:
    await grant_rights(world.admin_url, DATABASE, ROLES)
    app = await world.connect(ROLES.app)
    try:
        names = {r[0] for r in await app.fetch("SELECT extname FROM pg_extension")}
        assert {"pgcrypto", "citext", "pg_trgm", "pg_stat_statements"} <= names
    finally:
        await app.close()


def test_the_password_verifier() -> None:
    first = scram_verifier("a password", salt=b"0123456789abcdef")
    assert first == scram_verifier("a password", salt=b"0123456789abcdef")
    assert first.startswith("SCRAM-SHA-256$4096:") and "a password" not in first
    assert scram_verifier("a password") != scram_verifier("a password")


def test_env_lines_are_replaced_and_added() -> None:
    with tempfile.TemporaryDirectory() as folder:
        _env_lines(Path(folder))


def _env_lines(folder: Path) -> None:
    file = folder / ".env"
    file.write_text("# note\nA=1\nB=2\n", encoding="utf-8")
    set_values({"B": "3", "C": "4"}, file)
    assert file.read_text(encoding="utf-8") == "# note\nA=1\nB=3\nC=4\n"
    assert read_values(file) == {"A": "1", "B": "3", "C": "4"}
    assert read_values(folder / "missing") == {}


async def test_the_app_can_only_add_audit_rows(world: World) -> None:
    owner, app = await world.connect(ROLES.owner), await world.connect(ROLES.app)
    try:
        await owner.execute("CREATE TABLE audit_logs (id int, action text) PARTITION BY RANGE (id)")
        await owner.execute(AUDIT_GUARD)
        await owner.execute(AUDIT_GUARD_TRIGGER)
        # a month made later gets the guard by itself
        await owner.execute(
            "CREATE TABLE audit_logs_one PARTITION OF audit_logs FOR VALUES FROM (0) TO (100)"
        )
        await grant_rights(world.admin_url, DATABASE, ROLES)
        await app.execute("INSERT INTO audit_logs VALUES (1, 'kept')")
        for statement in (
            "UPDATE audit_logs SET action = 'x'",
            "DELETE FROM audit_logs",
            "TRUNCATE audit_logs",
            # the month's own table, where the right on the parent does not reach
            "UPDATE audit_logs_one SET action = 'x'",
            "DELETE FROM audit_logs_one",
            "TRUNCATE audit_logs_one",
        ):
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await app.execute(statement)
        assert await owner.fetchval("SELECT action FROM audit_logs") == "kept"
    finally:
        await owner.close()
        await app.close()
