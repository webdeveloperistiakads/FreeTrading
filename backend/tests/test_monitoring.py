"""Health pages and metrics: the fast one stays fast, the others are for staff, no personal data.

Phase: D10
"""

import re
import time

import httpx
import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core import database, metrics, monitoring
from app.core.config import Settings, get_settings
from app.main import create_app
from app.modules.ledger.dependencies import build_ledger_service
from conftest import LoggedIn, _test_url
from scripts.db_monthly_report import report
from tests.factories import DEFAULT_PASSWORD

TOKEN = "monitoring-test-token-0123456789abcdef"  # noqa: S105
BEARER = {"Authorization": f"Bearer {TOKEN}"}
LOGIN = "/api/v1/auth/login"


@pytest.fixture(autouse=True)
def fresh(monkeypatch: pytest.MonkeyPatch) -> None:
    metrics.reset()
    monkeypatch.setattr(get_settings(), "METRICS_TOKEN", TOKEN)


@pytest.fixture
def on_test_database(db_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(database, "engine", db_engine)


@pytest.fixture
def local_redis(monkeypatch: pytest.MonkeyPatch) -> None:
    """The health page asks Redis through its own connection: answer for it."""

    async def ping(url: str, queue: str | None = None) -> tuple[float, int | None]:
        return 0.4, 3 if queue else None

    monkeypatch.setattr(monitoring, "_ping", ping)


def value(page: str, line_name: str) -> float:
    found = re.search(rf"^{re.escape(line_name)} (\S+)$", page, re.MULTILINE)
    assert found, f"{line_name} is not on the page:\n{page}"
    return float(found.group(1))


async def test_health_is_fast_and_never_asks_the_database(db_engine: AsyncEngine) -> None:
    asked: list[str] = []
    event.listen(database.engine.sync_engine, "connect", lambda *a: asked.append("connect"))
    app = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http:
        began = time.perf_counter()
        for _ in range(50):
            assert (await http.get("/health")).status_code == 200
        each = (time.perf_counter() - began) / 50
    assert each < 0.1
    assert asked == []


async def test_a_visitor_gets_401_and_a_wrong_token_too(db_client: httpx.AsyncClient) -> None:
    for path in ("/health/deep", "/metrics"):
        assert (await db_client.get(path)).status_code == 401
        wrong = {"Authorization": f"Bearer {TOKEN}x"}
        assert (await db_client.get(path, headers=wrong)).status_code == 401


async def test_without_a_token_setting_no_token_is_accepted(
    db_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "METRICS_TOKEN", "")
    for given in ("Bearer ", "Bearer", ""):
        r = await db_client.get("/metrics", headers={"Authorization": given})
        assert r.status_code == 401


async def test_a_customer_gets_401(customer_user: LoggedIn) -> None:
    for path in ("/health/deep", "/metrics"):
        assert (await customer_user.client.get(path)).status_code == 401


async def test_an_admin_reads_both_pages(
    admin_user: LoggedIn, on_test_database: None, local_redis: None
) -> None:
    assert (await admin_user.client.get("/health/deep")).status_code == 200
    page = await admin_user.client.get("/metrics")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/plain; version=0.0.4")


def test_a_short_token_is_refused() -> None:
    with pytest.raises(ValueError, match="METRICS_TOKEN"):
        Settings(METRICS_TOKEN="short", _env_file=None)  # type: ignore[call-arg]


async def test_deep_health_reports_everything(
    client: httpx.AsyncClient,
    app_db: async_sessionmaker[AsyncSession],
    on_test_database: None,
    local_redis: None,
) -> None:
    async with app_db() as session:
        await session.execute(
            text(
                "INSERT INTO deferred_tasks (id, name, args, created_at) VALUES "
                "(gen_random_uuid(), 'sms.send_sms', '[]', now() - interval '20 minutes')"
            )
        )
        await session.commit()
    r = await client.get("/health/deep", headers=BEARER)
    assert r.status_code == 200, r.text
    body = r.json()
    checks = body["checks"]
    assert checks["database"]["status"] == "ok"
    assert checks["redis"] == {"status": "ok", "latency_ms": 0.4}
    assert checks["queue"]["status"] == "old"
    assert checks["queue"]["deferred_tasks"] == 1
    assert checks["queue"]["oldest_deferred_seconds"] >= 20 * 60
    assert checks["queue"]["waiting_in_queue"] == 3
    # the test database is built without migrations
    assert checks["migrations"]["newest"] == monitoring.newest_migration() is not None
    assert checks["migrations"]["status"] == "unknown"
    assert body["status"] == "degraded"


async def test_deep_health_answers_503_when_the_database_is_down(
    client: httpx.AsyncClient, local_redis: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def down() -> None:
        return None

    monkeypatch.setattr(monitoring, "database_numbers", down)
    r = await client.get("/health/deep", headers=BEARER)
    assert r.status_code == 503
    assert r.json()["checks"]["database"]["status"] == "down"
    page = (await client.get("/metrics", headers=BEARER)).text
    assert value(page, "freya_database_up") == 0
    assert "freya_deferred_tasks" not in page


async def test_metrics_count_requests_logins_and_texts_without_personal_data(
    app_db: async_sessionmaker[AsyncSession],
    on_test_database: None,
    local_redis: None,
) -> None:
    phone, email = "+8801812345678", "shopper@example.com"
    async with app_db() as session:
        from tests.factories import create_user

        await create_user(session, phone=phone, email=email)
        for status in ("sent", "sent", "failed"):
            await session.execute(
                text(
                    "INSERT INTO sms_messages (id, to_phone, template, parts, provider, status) "
                    "VALUES (gen_random_uuid(), :p, 'otp', 1, 'fake', :s)"
                ),
                {"p": phone, "s": status},
            )
        await session.commit()
    app = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    ) as http:
        for who, password in ((phone, "wrong-password-1"), (email, "wrong-password-1")):
            r = await http.post(LOGIN, json={"identifier": who, "password": password})
            assert r.status_code == 401, r.text
        await http.post(LOGIN, json={"identifier": "nobody@example.com", "password": "x" * 9})
        # personal data in addresses, which must not become labels
        await http.get(f"/api/v1/products/{phone}")
        await http.get(f"/nothing/{email}")
        await http.request("MADEUPMETHOD", "/health")
        r = await http.get("/metrics", headers=BEARER)
    assert r.status_code == 200, r.text
    page = r.text
    for personal in (phone, "01812345678", "1812345678", email, "@", "example.com", "wrong-"):
        assert personal not in page
    assert "MADEUPMETHOD" not in page
    route = 'method="GET",route="/api/v1/products/{slug}",status="404"'
    assert value(page, f"freya_http_requests_total{{{route}}}") == 1
    assert 'route="unmatched"' in page
    assert value(page, 'freya_failed_logins_total{reason="wrong_password"}') == 2
    assert value(page, 'freya_failed_logins_total{reason="no_account"}') == 1
    assert value(page, 'freya_sms_messages{status="sent",window="15m"}') == 2
    assert value(page, 'freya_sms_messages{status="failed",window="24h"}') == 1
    assert value(page, "freya_deferred_tasks") == 0
    assert value(page, "freya_celery_queue_length") == 3
    assert value(page, "freya_database_max_connections") > 0
    assert 0 <= value(page, "freya_database_cache_hit_ratio") <= 1
    assert value(page, "freya_orders_placed_total") == 0
    login = f'method="POST",route="{LOGIN}"'
    count = value(page, f"freya_http_request_duration_seconds_count{{{login}}}")
    top = value(page, f'freya_http_request_duration_seconds_bucket{{{login},le="+Inf"}}')
    assert count == top == 3


async def test_the_successful_password_is_not_counted_as_failed(
    customer_user: LoggedIn,
) -> None:
    assert customer_user.password == DEFAULT_PASSWORD
    assert not any(name.startswith(metrics.FAILED_LOGINS) for name in metrics.pending())


async def test_counts_survive_a_redis_outage(monkeypatch: pytest.MonkeyPatch) -> None:
    from redis.exceptions import ConnectionError as RedisConnectionError

    def broken() -> None:
        raise RedisConnectionError("down")

    metrics.count(metrics.ORDERS)
    real = metrics.get_redis
    monkeypatch.setattr(metrics, "get_redis", broken)
    assert await metrics.flush() is False
    assert metrics.pending() == {metrics.ORDERS: 1}
    monkeypatch.setattr(metrics, "get_redis", real)
    metrics.count(metrics.ORDERS)
    assert await metrics.flush() is True
    assert (await metrics.stored())[metrics.ORDERS] == 2
    assert metrics.pending() == {}


async def test_waiting_for_a_connection_is_seen() -> None:
    import asyncio

    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(
        _test_url(), poolclass=metrics.CountingPool, pool_size=1, max_overflow=0
    )
    try:
        async with engine.connect():
            second = asyncio.ensure_future(engine.connect().start())
            await asyncio.sleep(0.2)
            gauges = metrics.pool_gauges(engine.pool)
        await (await second).close()
        assert gauges == {
            "freya_db_pool_in_use": 1,
            "freya_db_pool_waiting": 1,
            "freya_db_pool_limit": 1,
        }
        assert metrics.pool_gauges(engine.pool)["freya_db_pool_waiting"] == 0
    finally:
        await engine.dispose()


async def test_slow_queries_are_counted(
    db_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "SLOW_QUERY_MS", 100)
    async with db_engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
        assert metrics.SLOW_QUERIES not in metrics.pending()
        await conn.execute(text("SELECT pg_sleep(0.15)"))
    assert metrics.pending()[metrics.SLOW_QUERIES] == 1


async def test_a_payout_run_leaves_its_duration(
    db_session: AsyncSession, fake_redis: object
) -> None:
    await build_ledger_service(db_session).run_payouts()
    found = await metrics.stored()
    assert found[metrics.PAYOUT_OK] == 1
    assert found[metrics.PAYOUT_STARTED] == 0
    assert found[metrics.PAYOUT_SECONDS] >= 0
    assert found[metrics.PAYOUT_FINISHED] > 0


async def test_a_failed_payout_run_is_noted() -> None:
    with pytest.raises(RuntimeError):
        async with metrics.timed_payout_run():
            raise RuntimeError("stopped")
    assert (await metrics.stored())[metrics.PAYOUT_OK] == 0


async def test_the_monthly_report_reads_only_and_has_every_part(
    app_db: async_sessionmaker[AsyncSession],
) -> None:
    async with app_db() as session:
        before = (await session.execute(text("SELECT count(*) FROM users"))).scalar()
    printed, kept = await report(_test_url())
    for title in (
        "Top 10 queries",
        "Indexes never used",
        "Indexes that may be bloated",
        "Table size and growth",
        "Capacity",
        "Traffic",
    ):
        assert f"## {title}" in printed
    assert "Last 30 days" in printed and "Cache hit rate" in printed
    assert "users" in kept["tables"]
    again, _ = await report(_test_url(), previous=kept)
    assert f"Changes since {kept['taken']}." in again
    async with app_db() as session:
        assert (await session.execute(text("SELECT count(*) FROM users"))).scalar() == before
