# Monitoring

Nothing is set up yet: this is the list to create once the servers exist.

## Health checks

| Address | Meaning |
| --- | --- |
| `GET /health` | The process answers. Returns the version. |
| `GET /health/ready` | 200 only when PostgreSQL and Redis answer, else 503. Search and storage are listed but do not fail it. |

Uptime check: call `/health/ready` **every minute** from outside; alert after 2 failures in a row.

## Error reporting (Sentry)

Off unless a DSN is set. Set `SENTRY_DSN` on the API and worker hosts, and `NEXT_PUBLIC_SENTRY_DSN`
(at build time) plus `SENTRY_DSN` on the website. Reports carry the error and the code location
only: no cookies, headers, bodies, query strings, SQL values, task arguments, local variables or
breadcrumbs, and phone numbers are masked. Performance traces are off.

## Alerts to create

| Alert | Rule | Where the number comes from | First action |
| --- | --- | --- | --- |
| Site down | `/health/ready` fails twice | Uptime check | Runbook: other problems, rollback |
| Error rate | More than **2 %** of requests are 5xx over 5 minutes | API log lines `logger: freya.access`, field `status` | Sentry, recent deploy, rollback |
| Failed SMS | More than **5 %** failed in **15 minutes** | `GET /api/v1/admin/sms-messages/summary` (`alert: true`, needs an admin login), or the worker log: `sms failed` against `sms sent` | Runbook: SMS is down |
| Webhook backlog | More than **100** messages waiting | Every 5 minutes: `select count(*) from webhooks_inbox where status = 'received';` | Is the worker running? |
| Failed webhooks | Any new row with `status = 'failed'` | Same table, column `error` | Fix the cause |
| Payment problems (online payments on) | Any open problem | Admin > Payment problems | Refund or review it the same day |
| Payment jobs | `could not expire an unpaid order`, or `payments.expire_holds` not run for 10 minutes | Worker log / Sentry | Restart worker and beat |
| Payout job failure | Task `payouts.run_weekly` or `ledger.daily` raises, or no run by 11:00 on payout day | Worker log / Sentry | Runbook: weekly payout |
| Beat stopped | No timed task for 45 minutes (`couriers.poll` runs every 30, shop stats every 10) | Worker log | Restart `beat` (only one) |
| Task queue | `LLEN celery` above 500 for 10 minutes | Redis | Add worker concurrency, look for a stuck task |
| Disk | Above **80 %** on the server, database or Meilisearch volume | Host and database provider | Free space or grow the disk |
| Database connections | Above 80 % of `max_connections` | Database provider | Runbook: database connections |
| Slow requests | p95 `duration_ms` above 800 over 10 minutes | Access log lines | `pg_stat_statements` |
| Certificate | Expires in under 14 days | Uptime check | Renew |
| Backup | No successful backup in 26 hours | Database provider | Fix, take one by hand |

Logs are JSON, one line each, with `request_id`. Phone numbers are masked and secrets redacted.
Keep them 30 days and limit who can read them.
