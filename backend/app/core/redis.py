"""One shared async Redis client.

Phase: 1, D (Redis outage)

Redis only speeds things up and counts things; a page or an order must not wait for it. A command
gets one try with short timeouts, and after two failures in a row the next commands fail at once for
a few seconds, so that a request with many of them waits only twice. One slow answer alone does not
switch Redis off. Callers already treat RedisError as
"go on without Redis" (or, for login limits, answer 503).
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

from redis.asyncio import Redis
from redis.asyncio.client import Pipeline
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError

from app.core.config import get_settings

CONNECT_SECONDS = 0.5
ANSWER_SECONDS = 0.5
LEAVE_ALONE_SECONDS = 5.0
FAILURES_BEFORE_PAUSE = 2


class _Breaker:
    def __init__(self) -> None:
        self.down_until = 0.0
        self.failures = 0

    async def run(self, call: Callable[[], Awaitable[Any]]) -> Any:
        if time.monotonic() < self.down_until:
            raise RedisConnectionError("Redis was unreachable a moment ago: not trying yet")
        try:
            result = await call()
        except (RedisConnectionError, RedisTimeoutError):
            self.failures += 1
            if self.failures >= FAILURES_BEFORE_PAUSE:
                self.down_until = time.monotonic() + LEAVE_ALONE_SECONDS
            raise
        self.failures = 0
        return result


class _FailFastPipeline(Pipeline):
    breaker: _Breaker

    async def execute(self, raise_on_error: bool = True) -> list[Any]:
        run = super().execute
        result: list[Any] = await self.breaker.run(lambda: run(raise_on_error))
        return result


class FailFastRedis(Redis):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.breaker = _Breaker()

    async def execute_command(self, *args: Any, **options: Any) -> Any:
        run = super().execute_command
        return await self.breaker.run(lambda: run(*args, **options))  # type: ignore[no-untyped-call]

    def pipeline(self, transaction: bool = True, shard_hint: str | None = None) -> Pipeline:
        pipe = _FailFastPipeline(
            self.connection_pool, self.response_callbacks, transaction, shard_hint
        )
        pipe.breaker = self.breaker
        return pipe


_client: Redis | None = None
# the event loop a client made here belongs to (None for one set by a test)
_loop: asyncio.AbstractEventLoop | None = None


def _running_loop() -> asyncio.AbstractEventLoop | None:
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return None


def get_redis() -> Redis:
    global _client, _loop
    loop = _running_loop()
    # a Celery task runs each time in a new loop, where an older connection cannot be used
    if _client is None or (_loop is not None and loop is not None and loop is not _loop):
        _loop = loop
        _client = FailFastRedis.from_url(
            get_settings().REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=CONNECT_SECONDS,
            socket_timeout=ANSWER_SECONDS,
            retry=Retry(NoBackoff(), 0),
        )
    return _client


def set_redis(client: Redis | None) -> None:
    """For tests: swap in a fake client."""
    global _client, _loop
    _client, _loop = client, None


async def close_redis() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
