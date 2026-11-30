# Load tests on the launch server

How to run the tests on your own computer, and the other tests (50 users, flash sale), is in
[../backend/scripts/loadtest/README.md](../backend/scripts/loadtest/README.md). This page is the
**login timing check** on the real server. It has never been run there: expect to correct small
things the first time.

## Why

200 logins at the same moment all succeed on the development computer, but take far more than the
target of 1 second (p95 3.6 to 5.2 s), because that computer checks only about 75 to 100 passwords
a second ([db-performance.md](db-performance.md), "Logins under load"). Only the launch server can
say whether it is fast enough.

## What you need

- **Before launch**, or on a staging server of the same size. Never against the live database.
- The server, with **real Redis** (the one kind and size you will launch with).
- A **second machine** for the load generator (the program that sends the logins), in the same
  region and private network, with this repository and `uv`. On one machine the two compete for the
  processor and the result says little.

## 1. A throwaway database and Redis numbers

On the server, make a database whose name contains `load` (for example `freya_load`) and give it
the tables, locations and demo catalog, with the address of that database in
`DATABASE_MIGRATE_URL` and `DATABASE_URL`:

```
alembic upgrade head
python -m scripts.import_locations
python -m scripts.seed
```

Use Redis database numbers that nothing else uses (for example `/13`, `/14` and `/15`). If your
provider offers only one, use a second Redis of the same kind and size.

## 2. A second API only for the test

Copy the server's `.env` to `loadtest.env` and change:

| Setting | Value |
| --- | --- |
| `ENV` | `development` (the load scripts refuse anything else) |
| `DEBUG` | `false` (debug logging would slow it down) |
| `DATABASE_URL`, `DATABASE_MIGRATE_URL`, `DATABASE_READ_URL` | the `freya_load` database (read: empty) |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | the spare Redis numbers |
| `SMS_PROVIDER`, `EMAIL_PROVIDER`, `COURIERS_MODE` | `fake` |
| `TRUSTED_PROXY_HOPS` | `1` |
| `WEB_CONCURRENCY`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | exactly what production will use |

Start it from the API image, listening on the **private** network address only:

```
docker run --rm --env-file loadtest.env -p 10.0.0.5:8020:8000 "$API_IMAGE:$IMAGE_TAG"
```

- `ENV=development` relaxes safety checks. This API must never be reachable from the internet:
  check the firewall, and stop it when the test is over.
- Reach it **directly**, not through nginx. Each test login pretends to come from its own address;
  nginx would replace that with the generator's address, and one address may log in only 30 times
  in 15 minutes.
- To test two API containers, start a second one on another port and give both addresses to
  `--host`.

## 3. Run it from the second machine

In its `backend/.env`: `ENV=development`, the same `DATABASE_URL` and `REDIS_URL` as above (the
script clears the login limits there between rounds).

```
cd backend
uv run python -m scripts.loadtest.prepare --shoppers 600 --out loadtest.json
uv run python -m scripts.loadtest.login_storm --data loadtest.json --logins 200 --rounds 5 \
    --limit-ms 1000 --host http://10.0.0.5:8020
```

`loadtest.json` holds the test password; delete it afterwards.

## Pass rule

**Pass:** in each of the 5 rounds all 200 logins succeed **and the slowest takes less than
1,000 ms**. The script then prints `RESULT login: PASS` and ends with exit code 0.

For each round write down `ok`, `p95_ms` and `max_ms`, and from the server's graphs the processor
use of the API and Redis. Also check that the generator machine was not at its own limit.

| Result | Meaning | Next |
| --- | --- | --- |
| PASS | Done | Keep the figures with the server's size |
| All succeed, too slow, API processor at 100 % | Not enough processor or memory speed | A bigger server or a second API host, then repeat. Or the owner accepts a slower target |
| All succeed, too slow, processor idle | Something else waits | Run `--logins 50`; use `scripts.loadtest.timed_app` to see where the time goes |
| Any 503 | Redis answers too late or is down | Do not launch. Check Redis latency and the API log for `Redis` errors |

Do not make the password hashing cheaper to pass: it is at the OWASP minimum.

## 4. Clean up

Stop the test API, drop `freya_load`, empty the three spare Redis numbers, delete `loadtest.env`
and `loadtest.json`.
