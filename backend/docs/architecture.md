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
2. Business rules live in `service.py`. A module may call ANOTHER module only through that module's `service.py`. Never import another module's `models.py` or `repository.py`.
3. All database queries live in `repository.py`.
4. Money is always an integer in poisha (1 BDT = 100 poisha). Never float. Format only at the edge.
5. Times are stored in UTC (timestamptz) and shown in Asia/Dhaka.
6. Every outside service goes through `app/integrations` with an interface and a fake for development and tests. No module calls an outside API directly.
7. Slow work goes to a Celery task, never inside a request.
8. Every database change is an Alembic migration. Never edit a migration that is already on main.
9. Secrets only in environment variables. `.env.example` has safe values only.
10. New module: copy `app/modules/_template/`, rename the classes, add it to `app/api/v1/router.py` and to `migrations/env.py`, list it in `docs/modules.md`.

## Integrations pattern

Each folder in `app/integrations/` has a `base.py` interface, a working `fake.py` (or `local.py`)
for development and tests, and real providers that raise `NotImplementedError("Phase N")` until built.
A factory in the folder's `__init__.py` (`get_sms_provider()`, `get_courier()`, ...) picks the
implementation from settings (`SMS_PROVIDER`, `COURIER_DEFAULT`, `STORAGE_BACKEND`, `EMAIL_PROVIDER`).

## Phase map

1 foundation (core, health, CI, locations); 2 accounts (auth, users); 3 catalog, search, content,
promotions; 4 cart, checkout, orders, payments (COD), invoices, notifications; 5 Seller Center
(sellers, KYC, shipping and couriers, webhooks); 6 admin and money (admin, ledger, plans, payouts,
refunds); 7 pharmacy, returns, engagement, support; 8 hardening and launch (bKash and Nagad after launch).
