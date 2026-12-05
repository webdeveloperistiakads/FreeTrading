# Connection pooling with PgBouncer (preparation for D5)

Nothing here is installed. It says what must be set when PgBouncer is put in front of the managed
PostgreSQL, and how to prove it works there. The numbers are starting values to check on that
server, not measured ones.

## Why

Every API worker and Celery process keeps its own pool. Processes x (pool + overflow) must stay
below `max_connections`; past it requests fail with "too many clients" (seen in the load test with
the development pool sizes, [db-performance.md](db-performance.md)). A pooler in **transaction
mode** lets many application connections share a few server connections: a server connection is
lent for one transaction and then goes to somebody else.

## What transaction mode means for this app

| Topic | State of the app | To do on the server |
| --- | --- | --- |
| Prepared statements (asyncpg) | `DB_PREPARED_STATEMENT_CACHE_SIZE=0` turns off both caches (SQLAlchemy's and asyncpg's) and gives every statement a name no other client can have. Tested: `backend/tests/test_db_pooler.py` | Set it to 0. PgBouncer 1.21+ can also track prepared statements (`max_prepared_statements`); try that only after a test shows it helps |
| `statement_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout` | Sent as **startup parameters** of each connection. PgBouncer refuses parameters it does not know, and ignoring them means they are **not applied** | Set them on the role (SQL below) **and** list them in `ignore_startup_parameters` |
| Long exception 1: named jobs (`long_job`) | `SET LOCAL statement_timeout` inside the transaction (`app/core/db_limits.py`): follows the transaction to whatever server connection it has | Nothing |
| Long exception 2: waiting on an outside company (`outside_wait`) | `SET LOCAL idle_in_transaction_session_timeout` in the same way | PgBouncer's own `idle_transaction_timeout` must be longer than this (120 s), or 0 |
| Jobs that commit many times (payout run) | The longer limit covers only the transaction that set it; the short transactions after it use the normal 30 s | Nothing |
| Advisory locks | Only `pg_advisory_xact_lock` (released at the end of the transaction) | Nothing |
| `FOR UPDATE SKIP LOCKED`, savepoints | Inside one transaction | Nothing |
| `LISTEN`, temporary tables, session `SET`, session advisory locks | Not used. They would break in transaction mode: do not add them | Nothing |
| Read-only role | `default_transaction_read_only` is set on the role | Its own small pool |
| Migrations | Use `DATABASE_MIGRATE_URL`; some build indexes outside a transaction | Point it **directly** at PostgreSQL, never at PgBouncer |

Role defaults, run once by an administrator:

```sql
ALTER ROLE freya_app SET statement_timeout = '30s';
ALTER ROLE freya_app SET lock_timeout = '5s';
ALTER ROLE freya_app SET idle_in_transaction_session_timeout = '15s';
ALTER ROLE freya_readonly SET statement_timeout = '30s';
ALTER ROLE freya_readonly SET lock_timeout = '5s';
ALTER ROLE freya_readonly SET idle_in_transaction_session_timeout = '15s';
```

They must match `DB_STATEMENT_TIMEOUT_MS`, `DB_LOCK_TIMEOUT_MS` and
`DB_IDLE_IN_TRANSACTION_TIMEOUT_MS`.

## Pool sizes the app uses

| | `WEB_CONCURRENCY` | `DB_POOL_SIZE` + `DB_MAX_OVERFLOW` | Most connections |
| --- | ---: | --- | ---: |
| Production example (2 containers) | 5 | 4 + 2 | 2 x 5 x 6 = 60, plus 4 Celery = **64** |
| Staging example (1 container) | 3 | 5 + 5 | 30, plus Celery |
| Development | 1 | 10 + 20 | 30 |

`DATABASE_READ_URL`, when set, is a second pool of the same size in each API process (reports
only). Celery tasks do not pool: each task opens one connection and closes it.

## Numbers for PgBouncer

For a managed server with 4 vCPUs and `max_connections` of 100 or more:

```ini
[databases]
freya      = host=<db host> port=5432 dbname=freya
freya_read = host=<db or replica host> port=5432 dbname=freya

[pgbouncer]
pool_mode = transaction
max_client_conn = 400          ; the app's 64, more hosts later, restarts that overlap
default_pool_size = 20         ; server connections for each user and database
reserve_pool_size = 5
reserve_pool_timeout = 3
max_db_connections = 40        ; leaves room for migrations, monitoring and people
query_wait_timeout = 10        ; seconds in the queue before an error, not for ever
idle_transaction_timeout = 150 ; longer than the longest allowed outside wait
server_idle_timeout = 600
ignore_startup_parameters = statement_timeout,lock_timeout,idle_in_transaction_session_timeout
auth_type = scram-sha-256
server_tls_sslmode = verify-full
```

Keep the app pools as they are (4 + 2) and `DB_PREPARED_STATEMENT_CACHE_SIZE=0`. Many managed
services offer a built-in pooler: check that it is in transaction mode and which of these it lets
you set.

## Test plan on the managed server (staging first)

1. Run the role SQL. Through PgBouncer, as `freya_app`, `SHOW statement_timeout` must say `30s`,
   `SHOW lock_timeout` `5s`, `SHOW idle_in_transaction_session_timeout` `15s`.
2. Run migrations through the direct address.
3. Set the app to PgBouncer with the cache setting 0. Run the smoke tests, then place, cancel and
   refund an order, run payouts and download a long report (the named long job).
4. Load test (`backend/scripts/loadtest`): 200 users, then the flash sale. Watch `SHOW POOLS`:
   `cl_waiting` should return to 0, and there must be no "prepared statement does not exist" or
   "already exists" error in any log.
5. Restart PgBouncer and fail the database over during a light load: requests may fail briefly and
   must recover without restarting the app (`pool_pre_ping` is on).
6. Compare p95 with and without PgBouncer, and with `default_pool_size` 10, 20 and 30. Keep the
   smallest pool that meets the targets in the runbook.
7. Rollback: point `DATABASE_URL` back at PostgreSQL and set the cache size to 100.
