"""Create the three database roles with the least rights each, and the database itself.

    uv run python -m scripts.db_roles                    # database "freya"
    uv run python -m scripts.db_roles --database freya_scale --no-write-env

    freya_owner     owns every table. Migrations only (DATABASE_MIGRATE_URL).
    freya_app       the API and the workers: reads and writes rows. It cannot create, change,
                    empty or drop a table, and cannot change or delete the money ledger.
    freya_readonly  reads only (DATABASE_READ_URL: reports, a future replica).

Needs a superuser address (--admin-url, or LOCAL_PG_SUPERUSER_URL in backend/.env). Passwords are
taken from the addresses already in backend/.env, else made here and written there. They are never
printed, and only a SCRAM verifier is sent to the server, never the password itself.
Safe to run again. For a computer of your own: any other host needs --allow-remote.

Phase: D0
"""

import argparse
import asyncio
import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from urllib.parse import urlsplit

import asyncpg

from scripts.env_file import read_values, set_values

LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
EXTENSIONS = ("pgcrypto", "citext", "pg_trgm", "pg_stat_statements")
# Tables whose rows are never changed or removed by the application (docs/db-integrity.md).
APPEND_ONLY = ("seller_ledger_entries", "audit_logs")


@dataclass(frozen=True)
class Roles:
    owner: str = "freya_owner"
    app: str = "freya_app"
    readonly: str = "freya_readonly"


def _b64(value: bytes) -> str:
    return base64.b64encode(value).decode()


def scram_verifier(password: str, salt: bytes | None = None, rounds: int = 4096) -> str:
    """What PostgreSQL stores for a password (SCRAM-SHA-256), made here so the password itself
    never reaches the server or its logs."""
    salt = salt or secrets.token_bytes(16)
    salted = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, rounds)
    client = hmac.new(salted, b"Client Key", hashlib.sha256).digest()
    server = hmac.new(salted, b"Server Key", hashlib.sha256).digest()
    stored = hashlib.sha256(client).digest()
    return f"SCRAM-SHA-256${rounds}:{_b64(salt)}${_b64(stored)}:{_b64(server)}"


async def _statement(conn: asyncpg.Connection, template: str, *values: str) -> None:
    """Run a statement whose names (%I) and texts (%L) the server quotes itself."""
    places = ", ".join(f"${n + 2}::text" for n in range(len(values)))
    sql = await conn.fetchval(f"SELECT format($1::text, {places})", template, *values)  # noqa: S608
    await conn.execute(sql)


async def _role(conn: asyncpg.Connection, name: str, password: str, options: str) -> None:
    exists = await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", name)
    verb = "ALTER" if exists else "CREATE"
    await _statement(
        conn,
        f"{verb} ROLE %I WITH LOGIN NOSUPERUSER NOCREATEROLE {options} PASSWORD %L",
        name,
        scram_verifier(password),
    )


async def create_roles(
    admin_url: str,
    database: str,
    passwords: dict[str, str],
    roles: Roles = Roles(),
    *,
    owner_may_create_databases: bool = True,
) -> None:
    """Roles, the database, its extensions and every grant."""
    conn = await asyncpg.connect(admin_url)
    try:
        # owners of local setups create the test database; production owners need not
        createdb = "CREATEDB" if owner_may_create_databases else "NOCREATEDB"
        await _role(conn, roles.owner, passwords[roles.owner], createdb)
        await _role(conn, roles.app, passwords[roles.app], "NOCREATEDB")
        await _role(conn, roles.readonly, passwords[roles.readonly], "NOCREATEDB")
        await _statement(
            conn, "ALTER ROLE %I SET default_transaction_read_only = on", roles.readonly
        )
        await _statement(conn, "GRANT pg_read_all_stats TO %I", roles.readonly)
        if not await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", database):
            await _statement(conn, "CREATE DATABASE %I OWNER %I", database, roles.owner)
        await _statement(conn, "ALTER DATABASE %I OWNER TO %I", database, roles.owner)
        await _statement(conn, "REVOKE ALL ON DATABASE %I FROM PUBLIC", database)
        for name in (roles.owner, roles.app, roles.readonly):
            await _statement(conn, "GRANT CONNECT ON DATABASE %I TO %I", database, name)
    finally:
        await conn.close()
    await grant_rights(admin_url, database, roles)


async def grant_rights(admin_url: str, database: str, roles: Roles = Roles()) -> None:
    """Extensions and table rights inside the database, for what exists and what comes later."""
    conn = await asyncpg.connect(admin_url, database=database)
    try:
        for extension in EXTENSIONS:
            await _statement(conn, "CREATE EXTENSION IF NOT EXISTS %I", extension)
        await _statement(conn, "ALTER SCHEMA public OWNER TO %I", roles.owner)
        await conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for name in (roles.app, roles.readonly):
            await _statement(conn, "GRANT USAGE ON SCHEMA public TO %I", name)
        rights = (
            (roles.app, "SELECT, INSERT, UPDATE, DELETE", "TABLES"),
            (roles.app, "USAGE, SELECT, UPDATE", "SEQUENCES"),
            (roles.readonly, "SELECT", "TABLES"),
            (roles.readonly, "SELECT", "SEQUENCES"),
        )
        for name, what, kind in rights:
            await _statement(conn, f"GRANT {what} ON ALL {kind} IN SCHEMA public TO %I", name)
            await _statement(
                conn,
                f"ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT {what} ON {kind} TO %I",
                roles.owner,
                name,
            )
        # the one change of structure the application may ask for: the next month of a log table
        function = "public.freya_create_partition(text, date)"
        if await conn.fetchval("SELECT to_regprocedure($1)::text", function):
            await conn.execute(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")
            await _statement(conn, f"GRANT EXECUTE ON FUNCTION {function} TO %I", roles.app)
        for table in (*APPEND_ONLY, "alembic_version"):
            if await conn.fetchval("SELECT to_regclass('public.' || $1::text)::text", table):
                what = "UPDATE, DELETE, TRUNCATE" + (
                    ", INSERT" if table == "alembic_version" else ""
                )
                await _statement(
                    conn, f"REVOKE {what} ON TABLE public.%I FROM %I", table, roles.app
                )
    finally:
        await conn.close()


def _password(values: dict[str, str], key: str, role: str) -> str:
    found = urlsplit(values.get(key, ""))
    if found.username == role and found.password:
        return found.password
    return secrets.token_hex(24)


async def main_async(args: argparse.Namespace) -> str:
    values = read_values()
    admin_url = args.admin_url or values.get("LOCAL_PG_SUPERUSER_URL", "")
    if not admin_url:
        raise SystemExit("Give --admin-url, or run scripts.local_pg init first.")
    parts = urlsplit(admin_url)
    if parts.hostname not in LOCAL_HOSTS and not args.allow_remote:
        raise SystemExit("That is not this computer. Add --allow-remote if you really mean it.")
    roles = Roles()
    keys = {
        roles.owner: "DATABASE_MIGRATE_URL",
        roles.app: "DATABASE_URL",
        roles.readonly: "DATABASE_READ_URL",
    }
    passwords = {role: _password(values, key, role) for role, key in keys.items()}
    await create_roles(admin_url, args.database, passwords, roles)
    if args.write_env:
        where = f"{parts.hostname}:{parts.port or 5432}/{args.database}"
        set_values(
            {
                key: f"postgresql+asyncpg://{role}:{passwords[role]}@{where}"
                for role, key in keys.items()
            }
        )
    return f"Roles {', '.join(keys)} are ready for database {args.database}."


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the freya database roles.")
    parser.add_argument("--database", default="freya")
    parser.add_argument("--admin-url", default="")
    parser.add_argument("--allow-remote", action="store_true")
    parser.add_argument("--no-write-env", dest="write_env", action="store_false")
    print(asyncio.run(main_async(parser.parse_args())))


if __name__ == "__main__":
    main()
