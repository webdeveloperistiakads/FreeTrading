# Monitoring

The API can report its own health and numbers. **No alert is set up yet:** nothing is installed,
and this is the list to create once the servers exist.

## Health checks

| Address | Who | Meaning |
| --- | --- | --- |
| `GET /health` | anybody | The process answers. Returns the version. Fast: no database. For load balancers. |
| `GET /health/ready` | anybody | 200 only when PostgreSQL and Redis answer, else 503. Search and storage are listed but do not fail it. |
| `GET /health/deep` | staff | Database and Redis (with the time they took), kept and queued tasks, migration revision. `ok`, `degraded` (look at it) or `down` (503). |
| `GET /metrics` | staff | The numbers below, in the Prometheus text format. |

Uptime check: call `/health/ready` **every minute** from outside; alert after 2 failures in a row.

**Staff** is a signed in member of staff asking through the private admin address ([api.md](api.md)). A monitoring program cannot log in: set `METRICS_TOKEN` (32 or
more random characters) and let it send `Authorization: Bearer <the token>`. The token also works
while the database is down; an admin login does not. Keep it secret like any password.

`degraded` means: a kept task is older than 10 minutes, the queue's Redis does not answer, or the
database is not at the migration this code expects.

**Limit by address:** in nginx, allow `/metrics` and `/health/deep` only from the monitoring
server's address. This is not switched on: the block is commented out in
[nginx.production.conf.example](../docker/nginx.production.conf.example). Once the server exists,
put its address there, remove the `#` marks, and do the same in the server's
`docker/nginx.production.conf`. Admins at other addresses are then refused too. `/health` and
`/health/ready` stay open to the uptime check.

## Metrics

| Metric | Meaning |
| --- | --- |
| `freya_http_requests_total{route,method,status}` | Requests answered |
| `freya_http_request_duration_seconds{route,method}` | Time to answer (histogram) |
| `freya_db_pool_in_use`, `_waiting`, `_limit` `{process}` | Each API process's database pool |
| `freya_db_slow_queries_total` | Queries slower than `SLOW_QUERY_MS` (200), API and workers |
| `freya_database_connections`, `freya_database_max_connections` | The whole database server |
| `freya_database_cache_hit_ratio` | Since the statistics were last reset |
| `freya_database_up`, `freya_redis_up`, `freya_migration_up_to_date` | 1 or 0 |
| `freya_orders_placed_total` | Orders placed |
| `freya_failed_logins_total{reason}` | Logins refused (limit refusals are the 429 requests) |
| `freya_deferred_tasks`, `freya_deferred_tasks_oldest_seconds` | Tasks kept while the queue was down |
| `freya_celery_queue_length` | Tasks waiting in the queue |
| `freya_payout_run_duration_seconds`, `_started_timestamp_seconds`, `_finished_timestamp_seconds`, `_ok` | The last payout run. `started` is 0 unless one is going on |
| `freya_sms_messages{status,window}` | Texts of the last `15m` and `24h`, by status |
| `freya_partitions_missing` | Months of the split log tables, this one and the next 3, that do not exist ([db-partitioning](../../docs/db-partitioning.md)) |
| `freya_replica_usable`, `freya_replica_lag_seconds` | Only with a read replica: 1 while reports read it, and how far behind it may be ([db-replica](../../docs/db-replica.md)) |

- Labels never hold anything about a person: a route is its pattern (`/api/v1/orders/{number}`).
- The totals are kept in Redis, so every API process and worker adds to the same numbers. Each
  process writes every 10 seconds, so the other processes' latest counts arrive that late.
- While Redis is down the page leaves the totals out and says `freya_redis_up 0`.
- If Redis is emptied, the totals start again at 0. Prometheus handles that.

Scrape every 60 seconds. One address is enough: every API process answers with the same totals.

```yaml
scrape_configs:
  - job_name: freya
    scheme: https
    metrics_path: /metrics
    authorization:
      credentials_file: /etc/prometheus/freya-token
    static_configs:
      - targets: ["api.example.com"]
```

## Who gets an alert

No names are decided yet. The owner gives each role a person and a phone number or email.

| Role | Gets |
| --- | --- |
| **On call developer** | Everything technical, at any hour |
| **Owner** | Site down, payout problems, SMS failures that last, backup failures |
| **Support lead** | Site down, SMS failures, payment problems: customers will ask |
| **Finance** | Payout and payment problems |

## Alerts to create

"Host" and "database provider" numbers come from the hosting company's own graphs: the API cannot
see CPU, disk or replica lag.

| Alert | Rule | Where the number comes from | Who | First action |
| --- | --- | --- | --- | --- |
| Site down | `/health/ready` fails twice | Uptime check | Developer, owner, support | `/health/deep`: which part is down? Runbook: rollback |
| Error rate | More than **2 %** of requests answer 5xx for 5 minutes | `freya_http_requests_total` | Developer | Sentry; was there a deploy? Roll back |
| Slow requests | p95 above 800 ms for 10 minutes | `freya_http_request_duration_seconds` | Developer | Which route? Then slow queries and pool waiting |
| Database connections | Above **70 %** of the maximum for 5 minutes | `freya_database_connections / freya_database_max_connections` | Developer | Runbook: database connections. Do not just raise the pool |
| Pool waiting | `freya_db_pool_waiting` above 0 for 5 minutes | Metrics | Developer | Look for slow queries; see [flash-sale-notes](../../docs/flash-sale-notes.md) |
| CPU | Above **60 %** for 15 minutes (API or database) | Host, database provider | Developer | Which process? Add an API host, or find the expensive query |
| Slow queries | More than 10 queries over **200 ms** in 5 minutes | `freya_db_slow_queries_total` | Developer | `pg_stat_statements`: top queries by total time |
| Cache hit rate | Under **99 %** for an hour | `freya_database_cache_hit_ratio` | Developer | New heavy query? Otherwise more database memory |
| Replica lag | `freya_replica_usable` 0 for 5 minutes (only with a read replica) | Metrics, database provider | Developer | Reports already read the main database by themselves. Repair the replica, or empty `DATABASE_READ_URL` |
| Disk | Above **80 %** on the server, database or search volume | Host, database provider | Developer, owner | Free space or grow the disk the same day |
| Missing partitions | `freya_partitions_missing` above 0 for 24 hours | Metrics | Developer | Is `beat` running? Worker log of `maintenance.partitions`. Then `scripts.db_partitions create`. Orders and logs keep working meanwhile |
| Kept tasks | Oldest `deferred_tasks` row older than **10 minutes** | `freya_deferred_tasks_oldest_seconds` above 600 | Developer | Is the queue's Redis up? Are `beat` and the worker running? |
| Task queue | Above 500 for 10 minutes | `freya_celery_queue_length` | Developer | Add worker concurrency, look for a stuck task |
| SMS failures | More than **10 %** failed in 15 minutes (and at least 10 texts) | `freya_sms_messages{window="15m"}` | Developer, support, owner | Runbook: SMS is down. The admin page already warns at 5 % |
| Payout run too long | Running for more than **10 minutes** | `time() - freya_payout_run_started_timestamp_seconds` above 600, while it is not 0 | Developer, finance | Worker log. A killed run is finished by running it again |
| Payout run failed | `freya_payout_run_ok` is 0, or no run by 11:00 on payout day | Metrics, worker log | Developer, finance | Runbook: weekly payout |
| Ledger job | `ledger.daily` raises | Worker log, Sentry | Developer, finance | Fix the cause; the job is safe to run again |
| Failed logins | Ten times the usual rate for 10 minutes | `freya_failed_logins_total` | Developer | Somebody guessing passwords? Check the addresses in the access log |
| Webhook backlog | More than **100** waiting | `select count(*) from webhooks_inbox where status = 'received';` | Developer | Is the worker running? |
| Failed webhooks | Any new row with `status = 'failed'` | Same table, column `error` | Developer | Fix the cause |
| Payment problems (online payments on) | Any open problem | Admin > Payment problems | Finance, support | Refund or review it the same day |
| Payment jobs | `could not expire an unpaid order`, or `payments.expire_holds` not run for 10 minutes | Worker log, Sentry | Developer | Restart worker and beat |
| Beat stopped | No timed task for 45 minutes | Worker log | Developer | Restart `beat` (only one) |
| Certificate | Expires in under 14 days | Uptime check | Developer | Renew |
| Backup | No successful backup in 26 hours | Database provider | Developer, owner | Fix it, take one by hand |

## Monthly review

On the first working day of the month, the developer runs the report (read only) and goes through
the list. Keep each month's report and sizes file.

```
uv run python -m scripts.db_monthly_report --save sizes-2027-01.json --previous sizes-2026-12.json > report-2027-01.md
```

Run it as the read only database role, which may see every query ([db-setup](../../docs/db-setup.md)).

- [ ] **Top 10 slow queries** (`pg_stat_statements`): anything new, or much slower than last month?
- [ ] **Unused indexes:** never used for two months running? Drop it in a migration. An index may be
      unused only because its feature is young, and a replica keeps its own counts.
- [ ] **Bloated indexes:** the figure is an estimate. Confirm, then `REINDEX INDEX CONCURRENTLY` at
      a quiet hour.
- [ ] **Table growth:** which tables grew most? Any with many dead rows and no recent vacuum?
- [ ] **Capacity against traffic:** orders, connections, cache hit rate and disk. At this growth,
      what runs out first, and in how many months?
- [ ] **Old months:** `uv run python -m scripts.db_partitions status`, then `archive --dry-run`, then
      `archive` ([db-partitioning](../../docs/db-partitioning.md)). Rows in a default partition?
- [ ] Look at the month's alerts. Change a threshold that cried wolf or stayed silent.
- [ ] After the review, reset the query counts so next month stands alone (database owner):
      `SELECT pg_stat_statements_reset();`

## Error reporting (Sentry)

Off unless a DSN is set. Set `SENTRY_DSN` on the API and worker hosts, and `NEXT_PUBLIC_SENTRY_DSN`
(at build time) plus `SENTRY_DSN` on the website. Reports carry the error and the code location
only: no cookies, headers, bodies, query strings, SQL values, task arguments, local variables or
breadcrumbs, and phone numbers are masked. Performance traces are off.

Logs are JSON, one line each, with `request_id`. Phone numbers are masked and secrets redacted.
Keep them 30 days and limit who can read them.
