"""HTTP calls to courier APIs: 10 second timeout, 3 retries with backoff for network errors only.

Phase: 5

A request that creates something (POST) is repeated only when it never reached the courier (the
connection failed). Repeating it after a lost answer could book the same parcel twice.
"""

import asyncio
from typing import Any

import httpx

from app.integrations.couriers.base import CourierError

TIMEOUT_SECONDS = 10.0
RETRIES = 3
BACKOFF_SECONDS = 0.5

# Tests put an httpx.MockTransport here. Nothing else ever sets it.
transport: httpx.AsyncBaseTransport | None = None


async def request(method: str, url: str, **kwargs: Any) -> dict[str, Any]:
    safe_to_repeat = method.upper() == "GET"
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS, transport=transport) as client:
        for attempt in range(RETRIES + 1):
            try:
                response = await client.request(method, url, **kwargs)
                break
            except httpx.TransportError as exc:
                never_sent = isinstance(exc, httpx.ConnectError | httpx.ConnectTimeout)
                if attempt == RETRIES or not (safe_to_repeat or never_sent):
                    raise CourierError(
                        f"could not reach the courier: {type(exc).__name__}"
                    ) from exc
                await asyncio.sleep(BACKOFF_SECONDS * 2**attempt)
    if response.status_code >= 400:
        raise CourierError(f"the courier answered {response.status_code}: {response.text[:300]}")
    try:
        body = response.json()
    except ValueError as exc:
        raise CourierError("the courier sent an answer that is not JSON") from exc
    if not isinstance(body, dict):
        raise CourierError("the courier sent an unexpected answer")
    return body
