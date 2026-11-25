"""Small in-app events (order_placed, order_delivered) other modules listen to.

Phase: 4
"""

from collections.abc import Awaitable, Callable
from typing import Any

Handler = Callable[[dict[str, Any]], Awaitable[None]]


def subscribe(name: str, handler: Handler) -> None:
    raise NotImplementedError("Phase 4")


async def publish(name: str, payload: dict[str, Any]) -> None:
    raise NotImplementedError("Phase 4")
