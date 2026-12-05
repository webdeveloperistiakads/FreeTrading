"""Shared test fixtures: test database, app client, fake Redis, SMS outbox, logged in users.

Phase: 2
"""

import importlib
import os
import pkgutil
from collections.abc import AsyncIterator, Callable, Iterator
from dataclasses import dataclass
from types import SimpleNamespace

import asyncpg

# before the app is imported: tests never read from a replica set in the developer's .env
os.environ["DATABASE_READ_URL"] = ""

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
from app.core.company import CompanySettings, get_company
from app.core.config import get_settings
from app.core.database import Base
from app.core.permissions import Role
from app.core.redis import set_redis
from app.integrations.sms.fake import FakeSmsProvider
from app.main import create_app
from app.modules.admin.dependencies import build_staff_service
from app.modules.users.models import User
from app.workers.tasks.sms import send_sms
from tests.factories import DEFAULT_PASSWORD, create_user
from tests.factories.front_door import cookie, use_front_door
from tests.factories.staff import sign_in_as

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
    settings = get_settings()
    return (
        # the owner role (it may create tables) when there is one
        make_url(settings.DATABASE_MIGRATE_URL or settings.DATABASE_URL)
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
def sms_outbox(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Never talk to Celery or a real SMS gateway in tests. Every SMS the app tries to send
    through the Celery task lands in this list as (phone, text)."""
    outbox: list[tuple[str, str]] = []
    FakeSmsProvider.outbox.clear()
    monkeypatch.setattr(
        send_sms, "delay", lambda phone, text, template="other": outbox.append((phone, text))
    )
    return outbox


@pytest.fixture(autouse=True)
def company_defaults(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Company details start empty in every test, whatever the developer's .env says. A test sets
    them with monkeypatch.setenv and get_company.cache_clear()."""
    monkeypatch.setitem(CompanySettings.model_config, "env_file", None)
    get_company.cache_clear()
    yield
    get_company.cache_clear()


@pytest.fixture(autouse=True)
def tasks_use_the_test_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """A task that a test runs must never write into the development database."""
    monkeypatch.setattr(
        "app.workers.db.get_settings", lambda: SimpleNamespace(DATABASE_URL=_test_url())
    )


class Clock:
    """A controllable clock for rate limit tests."""

    def __init__(self, now: float) -> None:
        self.now = now

    def time(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    import time as real_time

    fake = Clock(real_time.time())
    monkeypatch.setattr("app.core.rate_limit.time.time", fake.time)
    return fake


@pytest.fixture(autouse=True)
def task_calls(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[tuple[object, ...]]]:
    """Celery tasks that web requests queue are captured here instead of reaching a broker:
    {"search_index": [(product_id,)], "images": [(key, base, product_id, variant_id, alt)],
    "invoices": [(order_id,)], "book": [(shipment_id,)], "webhooks": [(inbox_id,)] ...}."""
    from app.workers.tasks.couriers import book_pickup, cancel_booking, process_webhook
    from app.workers.tasks.email import send_email
    from app.workers.tasks.images import process_uploaded_image
    from app.workers.tasks.invoices import build_invoice_pdf
    from app.workers.tasks.payouts import record_delivery
    from app.workers.tasks.returns import book_pickup as book_return_pickup
    from app.workers.tasks.returns import text_return
    from app.workers.tasks.search_index import reindex_all, update_product_index

    names = (
        "search_index",
        "images",
        "invoices",
        "reindex",
        "book",
        "cancel_booking",
        "webhooks",
        "ledger",
        "email",
        "return_pickup",
        "return_text",
    )
    calls: dict[str, list[tuple[object, ...]]] = {name: [] for name in names}
    for task, name in (
        (reindex_all, "reindex"),
        (book_pickup, "book"),
        (cancel_booking, "cancel_booking"),
        (process_webhook, "webhooks"),
        (record_delivery, "ledger"),
        (send_email, "email"),
        (book_return_pickup, "return_pickup"),
        (text_return, "return_text"),
    ):
        monkeypatch.setattr(task, "delay", lambda *a, n=name: calls[n].append(a))
    monkeypatch.setattr(build_invoice_pdf, "delay", lambda *a: calls["invoices"].append(a))
    monkeypatch.setattr(update_product_index, "delay", lambda *a: calls["search_index"].append(a))
    monkeypatch.setattr(process_uploaded_image, "delay", lambda *a: calls["images"].append(a))
    return calls


@pytest.fixture(autouse=True)
def fresh_search_and_storage() -> Iterator[None]:
    """An empty in-memory search index and in-memory file storage for every test."""
    from app.integrations.search import reset_fake_index, set_search_index
    from app.integrations.storage import set_storage
    from app.integrations.storage.memory import MemoryStorage

    reset_fake_index()
    set_search_index(None)
    set_storage(MemoryStorage())
    yield
    set_storage(None)


@pytest.fixture
def plans_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shop rates and paid plans, which are switched off at launch (PLANS_ENABLED)."""
    monkeypatch.setattr(get_settings(), "PLANS_ENABLED", True)


@pytest.fixture(autouse=True)
def fake_pdf() -> Iterator[list[str]]:
    """Never start a real PDF engine in tests. The HTML of every invoice lands in this list."""
    from app.integrations.pdf import set_pdf_renderer
    from app.integrations.pdf.fake import FakePdfRenderer

    FakePdfRenderer.rendered.clear()
    set_pdf_renderer(FakePdfRenderer())
    yield FakePdfRenderer.rendered
    set_pdf_renderer(None)


@pytest.fixture(autouse=True)
def fake_courier() -> Iterator[None]:
    from app.integrations.couriers.fake import FakeCourier

    FakeCourier.reset()
    yield
    FakeCourier.reset()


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
        for extension in ("pgcrypto", "citext", "pg_trgm"):
            await conn.execute(text(f"CREATE EXTENSION IF NOT EXISTS {extension}"))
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
    """App client whose requests use the rolled-back test session (no automatic CSRF header)."""
    http = _build_client(db_session, auto_csrf=False)
    yield http
    await http.aclose()


def _build_client(db_session: AsyncSession, *, auto_csrf: bool) -> httpx.AsyncClient:
    """An app client on the rolled-back test session. auto_csrf copies the freya_csrf cookie into
    the X-CSRF-Token header like the website does."""
    app = create_app()

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    http = httpx.AsyncClient(transport=transport, base_url="http://test")
    http.app = app  # type: ignore[attr-defined]  # so tests can override dependencies
    if auto_csrf:

        async def add_csrf(request: httpx.Request) -> None:
            staff = "freya_staff=" in request.headers.get("cookie", "")
            token = cookie(http, "freya_staff_csrf" if staff else "freya_csrf")
            if token and request.method not in ("GET", "HEAD", "OPTIONS"):
                request.headers["X-CSRF-Token"] = token

        http.event_hooks["request"].append(add_csrf)
    use_front_door(http, db_session)  # staff routes are asked for at their private addresses
    return http


@pytest_asyncio.fixture(loop_scope="session")
async def new_client(
    db_session: AsyncSession,
) -> AsyncIterator[Callable[[], httpx.AsyncClient]]:
    """Make more clients (for example a second device). Each has its own cookies."""
    made: list[httpx.AsyncClient] = []

    def factory() -> httpx.AsyncClient:
        http = _build_client(db_session, auto_csrf=True)
        made.append(http)
        return http

    yield factory
    for http in made:
        await http.aclose()


@dataclass
class LoggedIn:
    """A real signed in user (customers through POST /auth/login, staff with a staff session).
    `client` carries the cookies."""

    user: User
    password: str
    client: httpx.AsyncClient


async def _logged_in(db_session: AsyncSession, role: Role) -> AsyncIterator[LoggedIn]:
    user = await create_user(db_session, roles=(role,))
    http = _build_client(db_session, auto_csrf=True)
    if role is Role.ADMIN:  # the admin who may do everything: the owner
        await build_staff_service(db_session).make_owner(user.id)
    await sign_in_as(db_session, http, user)
    yield LoggedIn(user=user, password=DEFAULT_PASSWORD, client=http)
    await http.aclose()


@pytest_asyncio.fixture(loop_scope="session")
async def customer_user(db_session: AsyncSession) -> AsyncIterator[LoggedIn]:
    async for item in _logged_in(db_session, Role.CUSTOMER):
        yield item


@pytest_asyncio.fixture(loop_scope="session")
async def seller_user(db_session: AsyncSession) -> AsyncIterator[LoggedIn]:
    async for item in _logged_in(db_session, Role.SELLER_OWNER):
        yield item


@pytest_asyncio.fixture(loop_scope="session")
async def admin_user(db_session: AsyncSession) -> AsyncIterator[LoggedIn]:
    """The owner, signed in and freshly confirmed with the authenticator."""
    async for item in _logged_in(db_session, Role.ADMIN):
        yield item
