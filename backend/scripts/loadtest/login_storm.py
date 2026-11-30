"""200 people log in at the same moment.

    uv run python -m scripts.loadtest.login_storm --data loadtest.json --logins 200 \
        --host http://127.0.0.1:8020

Needs the shoppers made by scripts.loadtest.prepare. Each login uses its own connection and
address. --host takes several addresses with commas between them; the clients are spread over them
evenly, as a load balancer would. Before every round the login rate limits are removed from the
load test Redis. It passes only when every login of every round succeeds and the slowest took less
than --limit-ms.

Phase: D
"""

import argparse
import asyncio
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import httpx

from app.core.redis import close_redis, get_redis
from scripts.loadtest.flash_sale import SSL_CONTEXT, V, p95, pick
from scripts.loadtest.prepare import check_safe


async def forget_limits() -> None:
    redis = get_redis()
    keys = [key async for key in redis.scan_iter("rl:login_*", count=1000)]
    for start in range(0, len(keys), 500):
        await redis.delete(*keys[start : start + 500])


async def one(http: httpx.AsyncClient, data: dict[str, Any], number: int) -> tuple[int, str, float]:
    body = {"identifier": data["shoppers"][number]["phone"], "password": data["password"]}
    began = time.perf_counter()
    try:
        r = await http.post(f"{V}/auth/login", json=body)
    except httpx.TransportError as exc:
        return 0, type(exc).__name__, (time.perf_counter() - began) * 1000
    code = "" if r.status_code == 200 else r.json().get("error", {}).get("code", "?")
    return r.status_code, code, (time.perf_counter() - began) * 1000


async def storm(host: str, data: dict[str, Any], logins: int) -> list[tuple[int, str, float]]:
    clients = [
        httpx.AsyncClient(
            base_url=pick(host, n),
            timeout=60,
            verify=SSL_CONTEXT,
            headers={"X-Forwarded-For": f"12.{n // 250}.{n % 250}.1"},
        )
        for n in range(logins)
    ]
    try:
        return await asyncio.gather(*(one(http, data, n) for n, http in enumerate(clients)))
    finally:
        await asyncio.gather(*(http.aclose() for http in clients))


async def run(host: str, data: dict[str, Any], logins: int, rounds: int, limit_ms: int) -> bool:
    ok = True
    for number in range(1, rounds + 1):
        await forget_limits()
        began = time.perf_counter()
        results = await storm(host, data, logins)
        seconds = time.perf_counter() - began
        times = sorted(r[2] for r in results)
        failed = Counter(f"{status} {code}" for status, code, _ in results if status != 200)
        print(
            f"RESULT login: round={number} logins={logins} ok={logins - sum(failed.values())} "
            f"failed={dict(failed)} p50_ms={round(times[len(times) // 2])} "
            f"p95_ms={p95(times)} max_ms={round(times[-1])} seconds={seconds:.1f}",
            flush=True,
        )
        ok = ok and not failed and times[-1] < limit_ms
    await close_redis()
    print("RESULT login:", "PASS" if ok else "FAIL")
    return ok


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="http://127.0.0.1:8020")
    parser.add_argument("--data", type=Path, default=Path("loadtest.json"))
    parser.add_argument("--logins", type=int, default=200)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--limit-ms", type=int, default=1000)
    args = parser.parse_args()
    check_safe()
    data = json.loads(args.data.read_text(encoding="utf-8"))
    passed = asyncio.run(run(args.host, data, args.logins, args.rounds, args.limit_ms))
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
