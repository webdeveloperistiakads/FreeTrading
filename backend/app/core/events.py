"""Small in-app events (order_placed, order_delivered) other modules listen to.

Phase: 1

Events published during a request are held until the database commit succeeds
(see get_db in core/database.py), then handlers run. If the request fails, the
events are dropped. Outside a request (for example in a Celery task) publish()
runs the handlers immediately.

Handlers must be quick. Slow work belongs in a Celery task that the handler queues.
A failing handler is logged and never breaks the publisher or the other handlers.
"""

import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from typing import Any

logger = logging.getLogger("freya.events")

Handler = Callable[[dict[str, Any]], Awaitable[None]]
PendingEvents = list[tuple[str, dict[str, Any]]]

_handlers: dict[str, list[Handler]] = defaultdict(list)
_collector: ContextVar[PendingEvents | None] = ContextVar("event_collector", default=None)
Undo = Callable[[], Awaitable[None]]
_undo: ContextVar[list[Undo] | None] = ContextVar("undo_steps", default=None)


def subscribe(name: str, handler: Handler) -> None:
    if handler not in _handlers[name]:
        _handlers[name].append(handler)


def clear_handlers() -> None:
    """For tests."""
    _handlers.clear()


def start_collecting() -> PendingEvents:
    """Begin holding events until flush() or discard() (called by get_db)."""
    pending: PendingEvents = []
    _collector.set(pending)
    _undo.set([])
    return pending


def on_rollback(undo: Undo) -> None:
    """Undo something outside the database (a Redis counter) if the transaction fails.

    Outside a request this does nothing: the caller handles its own failures.
    """
    held = _undo.get()
    if held is not None:
        held.append(undo)


async def compensate() -> None:
    """Run the undo steps. Call after a rollback or a failed commit."""
    held = _undo.get()
    _undo.set(None)
    for undo in reversed(held or []):
        try:
            await undo()
        except Exception:
            logger.exception("undo step failed")


def discard(pending: PendingEvents) -> None:
    pending.clear()
    _collector.set(None)
    _undo.set(None)


async def flush(pending: PendingEvents) -> None:
    """Run the held events. Call only after the database commit succeeded."""
    _collector.set(None)
    _undo.set(None)
    held = list(pending)
    pending.clear()
    for name, payload in held:
        await _dispatch(name, payload)


async def publish(name: str, payload: dict[str, Any]) -> None:
    pending = _collector.get()
    if pending is not None:
        pending.append((name, payload))
        return
    await _dispatch(name, payload)


async def _dispatch(name: str, payload: dict[str, Any]) -> None:
    for handler in list(_handlers.get(name, [])):
        try:
            await handler(dict(payload))
        except Exception:
            logger.exception("event handler failed", extra={"event": name})
