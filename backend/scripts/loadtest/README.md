# Load tests

Only on a throwaway database whose name contains `load`, with `ENV=development`, against an API you
reach directly (the tests send their own `X-Forwarded-For` so that 500 buyers are not one visitor).

```
cd backend
createdb -h localhost -U freya freya_load
export DATABASE_URL=postgresql+asyncpg://freya:freya@localhost:5432/freya_load
uv run alembic upgrade head
uv run python -m scripts.import_locations
uv run python -m scripts.seed
# without Redis: uv run --with lupa python -m scripts.loadtest.fake_redis 6390, and point REDIS_URL,
# CELERY_BROKER_URL and CELERY_RESULT_BACKEND at redis://127.0.0.1:6390/0, /1 and /2
uv run uvicorn app.main:app --port 8020 --workers 4 --no-access-log --timeout-keep-alive 65      # in another terminal

uv run python -m scripts.loadtest.prepare --shoppers 600 --out loadtest.json

# 50 shoppers for 2 minutes (the launch target on the real server is 200)
uv run locust -f scripts/loadtest/locustfile.py --headless -u 50 -r 10 -t 2m --host http://127.0.0.1:8020

# 500 buyers for 50 pieces. Run prepare again first; logins are limited to 5 per phone in 15
# minutes, so clear the load test Redis between repeated runs.
uv run python -m scripts.loadtest.flash_sale --data loadtest.json --buyers 500

# 200 people logging in at the same moment (3 rounds; it fails above --limit-ms, 1000)
uv run python -m scripts.loadtest.login_storm --data loadtest.json --logins 200

# the ten queries run most, with their plans
uv run python -m scripts.loadtest.top_queries --data loadtest.json
```

On Windows do not use `--workers`: a worker can freeze until new connections arrive. Start one
uvicorn per port instead, and give `login_storm` and `flash_sale` all of them:
`--host http://127.0.0.1:8021,http://127.0.0.1:8022`.

The login check on the launch server, with its pass rule: [docs/loadtest.md](../../../docs/loadtest.md).

To see where each request spends its time, start `scripts.loadtest.timed_app:app` instead of
`app.main:app` (it writes one line a request to `TIMING_LOG`).

## Results, 2026-11-28

One Windows development computer (16 threads) running the test client, the API (4 uvicorn
processes), PostgreSQL 16 and the **stand-in** Redis. Search was the in-memory fake, no Celery
worker was running, and there was no nginx. These numbers say the code has no obvious bottleneck;
they say nothing about the launch server. Repeat on staging.

| Test | Result |
| --- | --- |
| 50 users, 2 minutes | 4,721 requests (39.8 per second), **0 failures** |
| Browse (home, categories, product, reviews, listing, search) | p95 **48 ms** |
| Checkout (cart add, cart, quote, place) | p95 **99 ms** |
| Flash sale, 500 buyers, 50 pieces, all at once | exactly **50 sales**, 450 "out of stock", no other error, **0 oversold**; 7 seconds; p95 of "place" 6.3 to 6.6 s (waiting in line for one stock row). Three runs in a row gave the same |

## Query plans, 2026-11-28

`pg_stat_statements` needs a database setting this computer's account cannot change, so
`top_queries` was used. The ten most frequent reads each took under 0.2 ms; the sequential scans
among them are on tables with fewer than 150 rows, which all have the needed index. Newest-first
lists without a matching index got one in migration `0012` (with 300,000 audit rows the audit list
went from 55 ms to 0.05 ms).
