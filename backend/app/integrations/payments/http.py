"""What the HTTP payment adapters share: one safe request, and reading an id from a callback.

Phase: 10
"""

import json
from collections.abc import Mapping
from typing import Any

import httpx

from app.integrations.payments.base import PaymentError

TIMEOUT_SECONDS = 15.0


async def call(
    company: str,
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    payload: dict[str, Any] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """The JSON object the provider answered. Errors never carry the request or the answer."""
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS, transport=transport) as client:
            response = await client.request(method, url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPStatusError as exc:
        raise PaymentError(f"{company} answered {exc.response.status_code}.") from None
    except (httpx.HTTPError, ValueError) as exc:
        raise PaymentError(f"{company} could not be reached ({type(exc).__name__}).") from None
    if not isinstance(data, dict):
        raise PaymentError(f"{company} sent an answer we cannot read.")
    return data


def id_from(query: Mapping[str, str], body: bytes, name: str) -> str | None:
    """The payment id of a callback: from its JSON body, else from its address."""
    value: Any = None
    if body:
        try:
            data = json.loads(body.decode("utf-8"))
            value = data.get(name) if isinstance(data, dict) else None
        except (UnicodeDecodeError, ValueError):
            value = None
    value = value or query.get(name)
    return value if isinstance(value, str) and 0 < len(value) <= 128 else None
