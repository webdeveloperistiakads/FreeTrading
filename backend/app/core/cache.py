"""Redis cache helpers and cache keys.

Phase: 3
"""

from typing import Any


def cache_key(*parts: str) -> str:
    raise NotImplementedError("Phase 3")


async def get_json(key: str) -> Any | None:
    raise NotImplementedError("Phase 3")


async def set_json(key: str, value: Any, ttl_seconds: int) -> None:
    raise NotImplementedError("Phase 3")
