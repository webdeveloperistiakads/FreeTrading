"""One shared async Redis client.

Phase: 1
"""

import asyncio

from redis.asyncio import Redis

from app.core.config import get_settings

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
        _client = Redis.from_url(
            get_settings().REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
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
