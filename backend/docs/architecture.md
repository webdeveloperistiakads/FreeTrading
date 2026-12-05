# Architecture

## Request flow

```
HTTP request
  -> router.py      read the request, validate with a schema
  -> service.py     business rules
  -> repository.py  database queries
  -> PostgreSQL

Slow work (SMS, courier booking, PDFs, payouts, search indexing)
  -> service.py queues a Celery task
  -> Redis -> worker (app/workers) -> integrations
```

Every response error uses one JSON shape (see `api.md`). Every request has an `X-Request-ID`
that appears in every log line.

## Module rules

1. `router.py` only handles HTTP: read the request, call the service, return a schema. No SQL and no business rules.
2. Business rules live in `service.py`. A module may call ANOTHER module only through that module's `service.py` (it is built with the `build_..._service` function in its `dependencies.py`; its `schemas.py`, `exceptions.py` and event names may be imported). Never import another module's `models.py` or `repository.py`: `tests/test_architecture.py` fails if one does.
3. All database queries live in `repository.py`.
4. Money is always an integer in poisha (1 BDT = 100 poisha). Never float. Format only at the edge.
5. Times are stored in UTC (timestamptz) and shown in Asia/Dhaka.
6. Every outside service goes through `app/integrations` with an interface and a fake for development and tests. No module calls an outside API directly.
7. Slow work goes to a Celery task, never inside a request.
8. Every database change is an Alembic migration. Never edit a migration that is already on main.
9. Secrets only in environment variables. `.env.example` has safe values only.
10. New module: copy `app/modules/_template/`, rename the classes, add it to `app/api/v1/router.py` and to `migrations/env.py`, list it in `docs/modules.md`.

## Events and Celery

`core/events.py` holds events published during a request until the database commit succeeds (`get_db`
commits, then flushes). If the request fails they are dropped. Handlers queue Celery tasks, so a task never
runs for data that was rolled back.

## Shared infrastructure (Phase 1)

| Helper | What it does |
| --- | --- |
| `core/redis.py` | One shared Redis client (tests swap in fakeredis). |
| `core/rate_limit.py` | `limit(key, max, window)` sliding window, 429 with Retry-After. Fails open if Redis is down unless `fail_open=False`. |
| `core/cache.py` | `get_json`, `set_json`, `delete_prefix`, `@cached(ttl, key)`. The cache never breaks a request. |
| `core/idempotency.py` | `idempotency_keys` table and `with_idempotency_key`. Hourly Celery job deletes keys older than 24 hours. |
| `core/phone.py` | Normalise Bangladesh phone numbers to E.164 and mask them for logs. |
| `core/logging.py` | JSON logs, request log line with user id, secrets and phone numbers scrubbed, Sentry when `SENTRY_DSN` is set. |

## Integrations pattern

Each folder in `app/integrations/` has a `base.py` interface, a working `fake.py` (or `local.py`)
for development and tests, and real providers that raise `NotImplementedError("Phase N")` until built.
A factory in the folder's `__init__.py` (`get_sms_provider()`, `get_courier()`, ...) picks the
implementation from settings (`SMS_PROVIDER`, `COURIER_DEFAULT`, `STORAGE_BACKEND`, `EMAIL_PROVIDER`).

## Security checks held by tests

| Rule | Test |
| --- | --- |
| Every route asks for a login unless it is on the public list; staff areas refuse customers | `tests/security/test_route_auth.py` |
| A shop cannot reach another shop's ids or data | `tests/security/test_seller_isolation.py` |
| No code, password, token or phone number in the logs; signed links expire; cookie and CORS rules | `tests/security/test_logs_and_links.py` |
| Module boundaries; money is never a float | `tests/test_architecture.py` |

CI also runs `bandit` and `pip-audit`. Operating the system: [runbook.md](runbook.md),
[monitoring.md](monitoring.md), [launch-checklist.md](launch-checklist.md).

## Phase map

1 foundation (core, health, CI, locations); 2 accounts (auth, users); 3 catalog, search, content,
promotions; 4 cart, checkout, orders, payments (COD), invoices, notifications; 5 Seller Center
(sellers, KYC, shipping and couriers, webhooks); 6 admin and money (admin, ledger, plans, payouts,
refunds); 7 pharmacy, returns, engagement, support; 8 hardening and launch (bKash and Nagad after launch).
