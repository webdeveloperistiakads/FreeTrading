"""The API with a stopwatch: where does a slow request spend its time? Load tests only.

    TIMING_LOG=timing.jsonl uv run uvicorn scripts.loadtest.timed_app:app --port 8020 --workers 4

For every request one line in TIMING_LOG:
    total     the whole request
    pool      waiting for a database connection from the process's pool
    lock      waiting for statements that take a lock (FOR UPDATE, advisory)
    sql       waiting for all other statements
    redis     waiting for Redis (redis_failed counts commands that failed)
    hash      hashing a password, including the wait for a hashing thread
    cpu       processor time this process used while the request ran (shared by every request
              running then, so compare it with the process's wall time, not between requests)
Each process also writes how late its event loop woke from a 50 ms sleep (`loop_lag`): a late
loop means something blocked it.
A statement's time is what the request waited, which includes waiting for the busy process to
come back to it; pg_stat_statements has the time inside the database.

Phase: D (load test analysis)
"""

import asyncio
import json
import os
import time
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from sqlalchemy import event

from app.core import security
from app.core.database import engine
from app.core.redis import _Breaker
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


_redis_run = _Breaker.run


async def _timed_redis(self: _Breaker, call: Any) -> Any:
    began = time.perf_counter()
    try:
        return await _redis_run(self, call)
    except Exception:
        _add("redis_failed", 1)
        raise
    finally:
        _add("redis", time.perf_counter() - began)


_Breaker.run = _timed_redis  # type: ignore[method-assign]


_in_hash_thread = security._in_hash_thread


async def _timed_hash(work: Any) -> Any:
    began = time.perf_counter()
    try:
        return await _in_hash_thread(work)
    finally:
        _add("hash", time.perf_counter() - began)


security._in_hash_thread = _timed_hash


def _write(line: dict[str, Any]) -> None:
    # one short line to a local file: blocking, and it only runs in load tests
    with LOG.open("a", encoding="utf-8") as out:
        out.write(f"{json.dumps(line)}\n")  # one write, so processes rarely mix their lines


async def _watch_loop() -> None:
    while True:
        began = time.perf_counter()
        await asyncio.sleep(0.05)
        late = time.perf_counter() - began - 0.05
        if late > 0.05:
            _write({"at": time.time(), "pid": os.getpid(), "loop_lag": late})


_watcher: asyncio.Task[None] | None = None


async def app(scope: Any, receive: Any, send: Any) -> None:
    global _watcher
    if _watcher is None:
        _watcher = asyncio.create_task(_watch_loop())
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
        _write(line)
