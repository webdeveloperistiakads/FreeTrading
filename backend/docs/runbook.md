# Runbook

What to do on a live system. Nothing here has been run against a real server yet: only the restore
drill and the load test were done, on one development computer. Alerts: [monitoring.md](monitoring.md).
What must exist before the first deploy: [launch-checklist.md](launch-checklist.md).

## The pieces

| Piece | Where | Number |
| --- | --- | --- |
| API (gunicorn with uvicorn workers) | `api1`, `api2` in `docker-compose.production.yml` | 2 |
| Celery worker | `worker` | 1 or more |
| Celery beat (timed jobs, payouts) | `beat` | **exactly 1**, on one host only |
| nginx (HTTPS) | `nginx` | 1 |
| Meilisearch | `meilisearch` | 1 |
| PostgreSQL 16, Redis 7 | managed, outside the compose file | |
| Pictures and private files | Cloudflare R2: `freya-public` (behind the CDN), `freya-private` (no public access) | |

Region: Singapore or Mumbai for the server, database and Redis.

## First setup of a host (staging first, then production)

1. A Linux server with Docker and the compose plugin. Open ports 22, 80 and 443 only.
2. In the deploy folder (`DEPLOY_PATH`): `docker-compose.production.yml`, `docker/deploy.sh`,
   `.env` (copy of `.env.production.example`, filled in, `chmod 600`),
   `docker/nginx.production.conf` (copy of the `.example`, real names) and the certificate in
   `docker/certs/`.
3. `docker login ghcr.io` with a token that may only read packages.
4. In the R2 settings allow `PUT` with `Content-Type` from the website's address on both buckets
   (browsers upload straight to storage).
5. Deploy once (next section). Then, once:

```
export IMAGE_TAG=$(cat .release)
docker compose -f docker-compose.production.yml exec api1 python -m scripts.import_locations
docker compose -f docker-compose.production.yml exec api1 python -m scripts.create_admin --phone 01XXXXXXXXX --name "Your Name"
docker compose -f docker-compose.production.yml exec worker celery -A app.workers.celery_app call search_index.reindex_all
```

Run `scripts.seed` on staging only (demo shops and products).

## Deploy

A push to `main` that changes the backend runs `.github/workflows/deploy.yml`: checks, build the
two images, staging, then production after a person approves it. It does nothing on a server until
the repository variable `DEPLOY_ENABLED` is `true` (the steps are at the top of that file).

By hand, on the host: `bash docker/deploy.sh deploy <image tag>`. The tag is the git commit.

The script pulls the images, runs `alembic upgrade head` as a one-off container, replaces `api1`,
waits for `/health/ready`, replaces `api2`, then the worker and beat. If a new container does not
become ready it starts the previous images again and exits with an error.

The website (Next.js) is deployed on its own host. Build it **after** the API is up, with
`NEXT_PUBLIC_API_URL`, `SERVER_RENDER_KEY` and `SITE_URL` set: the build stops if the API cannot be
reached.

## Rollback

```
bash docker/deploy.sh rollback
```

This starts the previous release's images. It never changes the database, which is why a migration
must keep the previous release working (next section). If both releases are broken, start an older
tag with `deploy.sh deploy <tag>`. If the data itself is damaged, see "Restore a backup".

## Run a migration

Every deploy runs `alembic upgrade head` first. By hand:

```
IMAGE_TAG=$(cat .release) docker compose -f docker-compose.production.yml run --rm migrate
```

Rules:

- **Expand, then contract.** First release: add the new column or table, keep the old one working.
  A later release: remove the old one. A single release never renames or drops something that the
  previous release reads.
- Never edit a migration that is already on `main`.
- On a large table, create indexes with `CREATE INDEX CONCURRENTLY` (in Alembic:
  `with op.get_context().autocommit_block(): op.create_index(..., postgresql_concurrently=True)`).
- Before a migration that changes data, take a snapshot of the database.
- Try it on staging first, with a copy of real data when there is one.
- **Migrations 0020 to 0024** (monthly partitions) are an exception to "expand, then contract":
  read [db-partitioning.md](../../docs/db-partitioning.md), "Moving an existing database", first.
- `alembic downgrade` is for development. On a live system prefer a new migration that fixes it.

## Backups

On the managed database turn on:

- point-in-time recovery,
- a daily backup kept **30 days**,
- `pg_stat_statements` (for slow queries),
- autovacuum left on its defaults,
- an alert at 80 % disk.

Full instructions, the measured times and what to do on a bad day:
[db-recovery.md](../../docs/db-recovery.md). `uv run python -m scripts.db_backup` makes a dump with a
checksum and a row count manifest, and `uv run python -m scripts.db_restore_drill` restores the
newest one into a new database and prints PASS or FAIL.

Also keep a weekly dump somewhere outside that provider:

```
pg_dump -Fc --no-owner -f freya-$(date +%F).dump "postgresql://USER@HOST:5432/freya"
```

(Give the password through `~/.pgpass`, never on the command line.) The dump holds customers' phone
numbers and addresses: encrypt it and limit who can read it. Turn on versioning for the private R2
bucket too; the database only stores the file names.

## Restore a backup

**Always restore into a new, empty database.** Never restore over the live one.

1. Managed point-in-time recovery: create a new instance at the wanted minute. Or from a dump:

```
createdb -h HOST -U USER freya_restored
pg_restore -h HOST -U USER -d freya_restored --no-owner --exit-on-error freya-2026-11-28.dump
```

2. Compare row counts with the source (run on both, then compare the two outputs):

```
psql -h HOST -U USER -d DBNAME -At <<'SQL'
select format('select %L, count(*) from %I.%I', tablename, schemaname, tablename)
from pg_tables where schemaname = 'public' order by tablename \gexec
SQL
```

3. Check the money and the schema: `select version_num from alembic_version;`,
   `select sum(total_poisha) from orders;`, `select sum(amount_poisha) from seller_ledger_entries;`.
4. To switch over: stop the worker and beat, point `DATABASE_URL` at the restored database, run
   the migrate job, restart the containers (`deploy.sh deploy $(cat .release)`), check
   `/health/ready`, then reindex search.
5. Orders placed after the restore point are lost from the database. Find them in the SMS provider's
   log and the courier panels before reopening.

### Restore drill, 2026-11-28 (development computer)

`pg_dump -Fc` of the development database (about 390 KB), restored into a new database
`freya_restore_check` in about 2 seconds with `--exit-on-error`: 57 tables and 2,674 rows, every
table's count equal to the source; the same indexes (243), constraints (231), sequences (3),
migration version (0011), order total and ledger total. Repeat this on the managed database before
launch and then every three months.

## Rotate a secret

Change the value in the host's `.env`, then `bash docker/deploy.sh deploy $(cat .release)` so the
containers start with it.

| Secret | Effect of changing it | Order of work |
| --- | --- | --- |
| `JWT_SECRET` | Everybody is logged out; pending login codes and local signed links stop working | Change, restart, tell the team |
| Database password | Containers cannot connect with the old one | Add a second database user with the new password, switch `DATABASE_URL`, restart, remove the old user |
| Redis password | Same | Change at the provider, then all three Redis addresses |
| `SERVER_RENDER_KEY` | Page builds are rate limited while the two sides differ | Change on the API, then on the website, rebuild the website |
| R2 keys | Uploads and downloads fail with the old key | Make a new key, switch, restart, delete the old key |
| `MEILI_MASTER_KEY` | Search fails until all containers have it | Change, restart `meilisearch` and the app containers, reindex |
| SMS, email, courier keys | That provider fails with the old key | Make the new one at the provider, switch, revoke the old |
| Courier webhook secrets | Their messages get 401 | Change here and in the courier panel at the same time; polling catches up |
| Deploy SSH key, registry token | Deploys fail | Replace in GitHub environments and on the host |

A secret that was exposed: rotate it now, then read the audit log and access logs for its use.

## SMS is down

Signs: the "failed SMS" alert, no login codes arriving.

1. Check the provider's status page and your balance.
2. Look at Admin panel, SMS log: the reason of each failed text (no credit, wrong key, sender ID).
   With `SMS_FALLBACK_PROVIDER=http_fallback` set, the second gateway takes over by itself after 3
   failures in a row. Otherwise change the `SMS_*` settings to another company and restart the API
   and the worker. All steps: [sms-setup.md](sms-setup.md).
3. Meanwhile customers with a password can still log in, and staff can confirm orders by phone.
4. Failed texts are retried three times; after that they are not sent again by themselves.

## A payment company is down

Only with online payments on. Signs: `payment start failed` or `payment check failed` in the logs,
customers stuck on "Waiting for your payment". Cash on delivery keeps working. If it lasts, set
`ONLINE_PAYMENTS_ENABLED=false` and restart. Afterwards open Admin > Payment problems and press
**Compare now**: money that arrived for cancelled orders is listed there. Turning the switch off also
refuses the company's callbacks; the comparison finds those payments.

## A courier is down

Signs: bookings show "failed" in the Seller Center, no tracking news.

1. There is no global switch: each shop picks a courier per parcel. Tell shops to **book with another
   courier** (a failed booking can be retried or booked elsewhere).
2. Parcels already booked stay with that courier. News is polled every 30 minutes and saved webhook
   messages are processed again by the same job, so nothing needs replaying after short outages.
3. Messages marked `failed` in `webhooks_inbox` (see the `error` column) are not retried by
   themselves; fix the cause first.

## Other problems

| Problem | What to do |
| --- | --- |
| `/health/ready` says `database: down` | Check the managed database and its connection limit (below) |
| `redis: down` | Logins and codes fail (they need Redis, and wait up to 2 s for it); browsing still works. Restore Redis; nothing in it must be saved |
| Search empty or old | `celery -A app.workers.celery_app call search_index.reindex_all` on the worker |
| Nothing slow happens (no SMS, no invoices) | Is the worker running? `docker compose ... logs worker`; check the queue length in Redis (`LLEN celery`) |
| Weekly payout job failed | Fix the cause, then **Admin > Payouts > Run**. Shops already paid stay paid and are passed over; a shop is never paid twice for one run day |
| Redis was down | Orders still go through. Tasks that could not be queued wait in the table `deferred_tasks`; the `tasks.redeliver` job queues them every minute once Redis and beat are back. Login codes are not kept. Log lines: "the task queue is unreachable" |
| A delivered parcel has no money entry | The daily job adds missing entries; it can run twice safely |
| Disk filling | Docker logs are capped; look at the Meilisearch volume and `docker system df` |

## Database connections

Each API worker process has its own pool. Keep this below the database's `max_connections`, with room
for the migration job and your own sessions:

```
2 containers x WEB_CONCURRENCY x (DB_POOL_SIZE + DB_MAX_OVERFLOW) + CELERY_CONCURRENCY
```

With the example values: 2 x 5 x 6 + 4 = 64. The app's defaults (10 + 20) with 9 workers would ask
for 540: set the values on every host. For more, put a pooler (PgBouncer) in front.

## Load tests

`scripts/loadtest` (see its README). Run them on staging, never on production with real customers.
The targets on the launch server are 200 users, p95 under 300 ms for browsing and under 800 ms for
checkout, no errors, and no oversold stock with 500 buyers for 50 pieces.
