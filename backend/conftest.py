"""Shared test fixtures: test database, app client, fake Redis, logged in users.

Phase: 1
"""

import importlib
import os
import pkgutil
from collections.abc import AsyncIterator, Iterator

import asyncpg
import fakeredis
import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import app.core.idempotency  # noqa: F401  (registers the idempotency_keys table)
import app.modules
from app.api.deps import get_db
from app.core import events
from app.core.config import get_settings
from app.core.database import Base
from app.core.redis import set_redis
from app.main import create_app

TEST_DB_NAME = "freya_test"

# Register every module's tables on Base.metadata.
for _module in pkgutil.iter_modules(app.modules.__path__):
    try:
        importlib.import_module(f"app.modules.{_module.name}.models")
    except ModuleNotFoundError:
        pass


def _test_url() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit
    return (
        make_url(get_settings().DATABASE_URL)
        .set(database=TEST_DB_NAME)
        .render_as_string(hide_password=False)
    )


async def _ensure_database(url: str) -> None:
    parsed = make_url(url)
    conn = await asyncpg.connect(
        user=parsed.username,
        password=parsed.password,
        host=parsed.host,
        port=parsed.port,
        database="postgres",
    )
    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", parsed.database
        )
        if not exists:
            await conn.execute(f'CREATE DATABASE "{parsed.database}"')
    finally:
        await conn.close()


@pytest.fixture(autouse=True)
def fake_redis() -> Iterator[fakeredis.FakeAsyncRedis]:
    """Every test gets an empty in-memory Redis. Tests never need a real Redis."""
    client = fakeredis.FakeAsyncRedis(server=fakeredis.FakeServer(), decode_responses=True)
    set_redis(client)
    yield client
    set_redis(None)


@pytest.fixture(autouse=True)
def clean_event_handlers() -> Iterator[None]:
    events.clear_handlers()
    yield
    events.clear_handlers()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def db_engine() -> AsyncIterator[AsyncEngine]:
    """Test database: create the schema once per session and drop it at the end."""
    url = _test_url()
    try:
        await _ensure_database(url)
    except Exception as exc:
        pytest.skip(f"test database not available: {exc}")
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(loop_scope="session")
async def db_session(db_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """A session inside a transaction that is rolled back after the test."""
    async with db_engine.connect() as conn:
        transaction = await conn.begin()
        session = async_sessionmaker(
            conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )()
        yield session
        await session.close()
        await transaction.rollback()


@pytest_asyncio.fixture(loop_scope="session")
async def app_db(
    db_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Point the real get_db (commit and events) at the test database; empty tables after."""
    maker = async_sessionmaker(db_engine, expire_on_commit=False)
    monkeypatch.setattr("app.core.database.SessionLocal", maker)
    yield maker
    async with db_engine.begin() as conn:
        names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        await conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest_asyncio.fixture(loop_scope="session")
async def client() -> AsyncIterator[httpx.AsyncClient]:
    """App client that needs no database."""
    app = create_app()
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


@pytest_asyncio.fixture(loop_scope="session")
async def db_client(db_session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    """App client whose requests use the rolled-back test session."""
    app = create_app()

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


@pytest.fixture
def customer_user() -> None:
    pytest.skip("Phase 2: logged in customer")


@pytest.fixture
def seller_user() -> None:
    pytest.skip("Phase 2: logged in seller")


@pytest.fixture
def admin_user() -> None:
    pytest.skip("Phase 2: logged in admin")
