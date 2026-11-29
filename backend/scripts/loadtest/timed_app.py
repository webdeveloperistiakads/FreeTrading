"""The API with a stopwatch: where does a slow request spend its time? Load tests only.

    TIMING_LOG=timing.jsonl uv run uvicorn scripts.loadtest.timed_app:app --port 8020 --workers 4

For every request one line in TIMING_LOG:
    total     the whole request
    pool      waiting for a database connection from the process's pool
    lock      waiting for statements that take a lock (FOR UPDATE, advisory)
    sql       waiting for all other statements
    cpu       processor time this process used while the request ran (shared by every request
              running then, so compare it with the process's wall time, not between requests)
A statement's time is what the request waited, which includes waiting for the busy process to
come back to it; pg_stat_statements has the time inside the database.

Phase: D (load test analysis)
"""

import json
import os
import time
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from sqlalchemy import event

from app.core.database import engine
from app.main import app as real_app

LOG = Path(os.environ.get("TIMING_LOG", "timing.jsonl"))
_current: ContextVar[dict[str, float] | None] = ContextVar("timing", default=None)


def _add(key: str, seconds: float) -> None:
    held = _current.get()
    if held is not None:
        held[key] = held.get(key, 0.0) + seconds


_pool = engine.sync_engine.pool
_connect = _pool.connect


def _timed_connect() -> Any:
    began = time.perf_counter()
    try:
        return _connect()
    finally:
        _add("pool", time.perf_counter() - began)


_pool.connect = _timed_connect  # type: ignore[method-assign]


def _before(conn: Any, cursor: Any, sql: str, params: Any, context: Any, many: bool) -> None:
    context._timed = time.perf_counter()


def _after(conn: Any, cursor: Any, sql: str, params: Any, context: Any, many: bool) -> None:
    kind = "lock" if "FOR UPDATE" in sql or "pg_advisory" in sql else "sql"
    _add(kind, time.perf_counter() - context._timed)
    _add("statements", 1)


event.listen(engine.sync_engine, "before_cursor_execute", _before)
event.listen(engine.sync_engine, "after_cursor_execute", _after)


async def app(scope: Any, receive: Any, send: Any) -> None:
    if scope["type"] != "http":
        await real_app(scope, receive, send)
        return
    held: dict[str, float] = {}
    token = _current.set(held)
    status = 0

    async def watch(message: Any) -> None:
        nonlocal status
        if message["type"] == "http.response.start":
            status = message["status"]
        await send(message)

    began, cpu = time.perf_counter(), time.process_time()
    try:
        await real_app(scope, receive, watch)
    finally:
        _current.reset(token)
        line = {
            "at": time.time(),
            "pid": os.getpid(),
            "path": scope["path"],
            "status": status,
            "total": time.perf_counter() - began,
            "cpu": time.process_time() - cpu,
            **held,
        }
        # one short line to a local file: blocking, and it only runs in load tests
        with LOG.open("a", encoding="utf-8") as out:  # noqa: ASYNC230
            out.write(json.dumps(line) + "\n")
