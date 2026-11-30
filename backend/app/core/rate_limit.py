"""Redis sliding window rate limits for OTP, login, tracking, checkout.

Phase: 1
"""

import hmac
import logging
import math
import time
import uuid

from redis.exceptions import RedisError
from starlette.requests import Request

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.redis import get_redis

logger = logging.getLogger("freya.rate_limit")


def client_ip(request: Request) -> str:
    """The caller's IP. Each of our proxies appends the address it saw to X-Forwarded-For, so the
    entry TRUSTED_PROXY_HOPS from the right is the real client. Entries further left were sent by
    the client itself: believing them would let one visitor dodge every per address limit."""
    hops = get_settings().TRUSTED_PROXY_HOPS
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded and hops:
        entries = [e.strip() for e in forwarded.split(",")]
        return entries[-min(hops, len(entries))]
    return request.client.host if request.client else "unknown"


SERVER_KEY_HEADER = "x-freya-server-key"


def is_site_server(request: Request) -> bool:
    """True for requests of the website's own server (it builds pages for everybody from one
    address, so the per visitor limits do not apply to it). A browser never has the key."""
    expected = get_settings().server_render_key
    given = request.headers.get(SERVER_KEY_HEADER, "")
    return bool(expected) and hmac.compare_digest(given.encode(), expected.encode())


def _wait(seconds: int) -> str:
    if seconds < 120:
        return f"{seconds} seconds"
    return f"{math.ceil(seconds / 60)} minutes"


async def limit(
    key: str,
    max_requests: int,
    window_seconds: int,
    *,
    fail_open: bool = True,
    now: float | None = None,
    message: str = "",
) -> None:
    """Allow at most max_requests per key in any window_seconds (sliding window).

    Raises a 429 AppError with a Retry-After header when the limit is passed. Blocked calls
    are not counted. If Redis is down the call is allowed (fail_open) and a warning is logged;
    pass fail_open=False for security sensitive limits to answer 503 instead.
    """
    redis = get_redis(patient=not fail_open)
    redis_key = f"rl:{key}"
    moment = time.time() if now is None else now
    member = f"{moment}:{uuid.uuid4().hex}"
    try:
        async with redis.pipeline(transaction=True) as pipe:
            pipe.zremrangebyscore(redis_key, 0, moment - window_seconds)
            pipe.zadd(redis_key, {member: moment})
            pipe.zcard(redis_key)
            pipe.zrange(redis_key, 0, 0, withscores=True)
            pipe.expire(redis_key, window_seconds + 1)
            results = await pipe.execute()
        count: int = results[2]
        if count > max_requests:
            await redis.zrem(redis_key, member)
            oldest = float(results[3][0][1])
            retry_after = max(1, math.ceil(oldest + window_seconds - moment))
            raise AppError(
                "rate_limited",
                message.format(wait=_wait(retry_after))
                if message
                else f"Too many requests. Try again in {retry_after} seconds.",
                429,
                {"retry_after_seconds": retry_after},
                headers={"Retry-After": str(retry_after)},
            )
    except RedisError as exc:
        logger.warning("rate limit store unavailable", extra={"error": str(exc)})
        if not fail_open:
            raise AppError("service_unavailable", "Please try again in a moment.", 503) from exc
