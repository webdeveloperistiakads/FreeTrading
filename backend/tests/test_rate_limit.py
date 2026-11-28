import httpx
import pytest
from fastapi import FastAPI
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core import redis as redis_module
from app.core.errors import AppError
from app.core.rate_limit import limit
from app.main import create_app


async def test_allows_up_to_max_then_429_with_retry_after() -> None:
    for i in range(3):
        await limit("otp:+8801712345678", 3, 60, now=1000.0 + i)
    with pytest.raises(AppError) as caught:
        await limit("otp:+8801712345678", 3, 60, now=1003.0)
    error = caught.value
    assert error.status_code == 429
    assert error.code == "rate_limited"
    assert error.headers["Retry-After"] == "57"  # oldest call at 1000 leaves the window at 1060


async def test_blocked_calls_do_not_count_and_window_slides() -> None:
    await limit("k", 1, 10, now=100.0)
    for t in (101.0, 102.0, 103.0):
        with pytest.raises(AppError):
            await limit("k", 1, 10, now=t)
    await limit("k", 1, 10, now=110.5)  # the first call is now outside the window


async def test_keys_are_independent() -> None:
    await limit("a", 1, 60)
    await limit("b", 1, 60)


async def test_endpoint_returns_429_error_shape_and_header() -> None:
    app: FastAPI = create_app()

    @app.get("/_limited")
    async def limited() -> dict[str, bool]:
        await limit("test:endpoint", 2, 60)
        return {"ok": True}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        assert (await http.get("/_limited")).status_code == 200
        assert (await http.get("/_limited")).status_code == 200
        blocked = await http.get("/_limited")
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1
    error = blocked.json()["error"]
    assert error["code"] == "rate_limited"
    assert error["request_id"]
    assert error["details"]["retry_after_seconds"] >= 1


class _BrokenRedis:
    def pipeline(self, *args: object, **kwargs: object) -> object:
        raise RedisConnectionError("down")


async def test_redis_down_fails_open_or_503() -> None:
    redis_module.set_redis(_BrokenRedis())  # type: ignore[arg-type]
    await limit("x", 1, 60)  # fail open: no error
    with pytest.raises(AppError) as caught:
        await limit("x", 1, 60, fail_open=False)
    assert caught.value.status_code == 503


def test_client_ip_prefers_forwarded_for() -> None:
    from starlette.requests import Request

    from app.core.rate_limit import client_ip

    scope = {
        "type": "http",
        "headers": [(b"x-forwarded-for", b"198.51.100.7, 203.0.113.9")],
        "client": ("10.0.0.1", 1234),
    }
    assert client_ip(Request(scope)) == "203.0.113.9"
    assert (
        client_ip(Request({"type": "http", "headers": [], "client": ("1.2.3.4", 1)})) == "1.2.3.4"
    )
