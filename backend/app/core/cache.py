"""Redis cache helpers and cache keys.

Phase: 1
"""

import functools
import inspect
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any, get_type_hints

from pydantic import TypeAdapter
from pydantic_core import to_jsonable_python
from redis.exceptions import RedisError

from app.core.redis import get_redis

logger = logging.getLogger("freya.cache")

KeyBuilder = str | Callable[..., str]


def cache_key(*parts: object) -> str:
    return ":".join(str(part) for part in parts)


async def get_json(key: str) -> Any | None:
    """Cached value, or None when missing or Redis is down (the cache never breaks a request)."""
    try:
        raw = await get_redis().get(key)
    except RedisError as exc:
        logger.warning("cache read failed", extra={"error": str(exc)})
        return None
    return None if raw is None else json.loads(raw)


async def set_json(key: str, value: Any, ttl_seconds: int) -> None:
    try:
        payload = json.dumps(to_jsonable_python(value))
        await get_redis().set(key, payload, ex=ttl_seconds)
    except RedisError as exc:
        logger.warning("cache write failed", extra={"error": str(exc)})


async def delete_prefix(prefix: str) -> int:
    """Delete every key that starts with prefix. Returns how many were deleted."""
    deleted = 0
    try:
        redis = get_redis()
        async for key in redis.scan_iter(match=f"{prefix}*", count=500):
            deleted += int(await redis.delete(key))
    except RedisError as exc:
        logger.warning("cache delete failed", extra={"error": str(exc)})
    return deleted


def cached[**P, R](
    ttl: int, key: KeyBuilder
) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]:
    """Cache an async service function's result in Redis for ttl seconds.

    key is a string, or a function that gets the same arguments and returns a string.
    The return annotation is used to rebuild the value (so pydantic models and lists of
    models survive the round trip). Arguments must make the key unique, for example
    cached(86400, lambda division_id=None: f"locations:districts:{division_id}").
    """

    def decorator(func: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
        hints = get_type_hints(func)
        adapter: TypeAdapter[Any] | None = (
            TypeAdapter(hints["return"]) if "return" in hints else None
        )

        @functools.wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            cache_name = key(*args, **kwargs) if callable(key) else key
            hit = await get_json(cache_name)
            if hit is not None:
                return adapter.validate_python(hit) if adapter else hit  # type: ignore[no-any-return]
            value = await func(*args, **kwargs)
            await set_json(cache_name, value, ttl)
            return value

        wrapper.__signature__ = inspect.signature(func)  # type: ignore[attr-defined]
        return wrapper

    return decorator


async def remember[T](
    key: str, ttl_seconds: int, build: Callable[[], Awaitable[T]], kind: Any
) -> T:
    """Return the cached value for key, or build it, cache it for ttl_seconds and return it.

    kind is the type to rebuild the value as (for example CursorPage[ProductCard]).
    """
    adapter: TypeAdapter[Any] = TypeAdapter(kind)
    hit = await get_json(key)
    if hit is not None:
        return adapter.validate_python(hit)  # type: ignore[no-any-return]
    value = await build()
    await set_json(key, value, ttl_seconds)
    return value
