"""Stops double orders from double clicks.

Phase: 4
"""

from collections.abc import Awaitable, Callable
from typing import Any


async def with_idempotency_key(
    key: str, action: Callable[[], Awaitable[Any]], ttl_seconds: int = 86400
) -> Any:
    """Run action once per key; repeat calls return the first result."""
    raise NotImplementedError("Phase 4")
