# Freya Trading API

The Python backend for Freya Trading. Frontend: [`../frontend`](../frontend) (Next.js).
Built so far: the foundation (Phase 1), accounts (Phase 2), catalog, search and content (Phase 3),
cart, checkout, orders, cash on delivery and invoices (Phase 4), the Seller Center and couriers
(Phase 5), admin and money (Phase 6), pharmacy, returns, reviews and support (Phase 7), and hardening,
load tests and deploy files (Phase 8), and an SMS provider for any gateway with an HTTP API
(`docs/sms-setup.md`, tested with fake gateways only). Online payments with bKash and Nagad (Phase 10) are built
behind a switch that is off, tested with a pretend company only (`docs/payments.md`). Nothing is
deployed yet, and the real email provider is not written: see `docs/launch-checklist.md`.

## Stack

Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async) + asyncpg, Alembic, PostgreSQL 16, Redis 7,
Celery, Meilisearch, S3 / Cloudflare R2 (MinIO locally), pytest, ruff, mypy, Docker, uv.

## Run with Docker

```
cd backend
cp .env.example .env
make dev            # API, worker, beat, PostgreSQL, Redis, Meilisearch, MinIO
docker compose exec api alembic upgrade head
docker compose exec api python -m scripts.import_locations
docker compose exec api python -m scripts.seed          # the storefront's demo catalog
```

Open http://localhost:8010/docs (the port is `API_PORT`). Health: http://localhost:8010/health and /health/ready.

## Run without Docker

For development before Docker is installed. You need PostgreSQL 16 and [uv](https://docs.astral.sh/uv/).

```
cd backend
cp .env.example .env
uv sync
# once, in psql as the postgres user:
#   CREATE ROLE freya LOGIN PASSWORD 'freya' CREATEDB;
#   CREATE DATABASE freya OWNER freya;
uv run alembic upgrade head
uv run python -m scripts.import_locations   # 8 divisions, 64 districts, all upazilas
uv run python -m scripts.seed               # demo shops, 141 products, banners, flash sale, footer pages
# only the footer pages, no demo data:  uv run python -m scripts.seed --pages-only
# company details (invoice, footer, texts): the COMPANY_* settings in .env
uv run uvicorn app.main:app --reload --port 8010   # same as: make run
```

Redis, Meilisearch and MinIO are optional here. The app starts without them, `/health/ready`
reports them as `down` (and returns 503 while Redis or the database is down), the fake SMS, email
and courier providers still work, and the tests use fakes. Without `make`, run the commands from
the `Makefile` directly (for example `uv run pytest`).

### Orders without Docker

- **Redis** is needed for log in codes, so for a full order by hand run a Redis (or a compatible
  server) on `localhost:6379`. On Windows set `REDIS_URL=redis://127.0.0.1:6379/0` (and the two
  `CELERY_*` URLs the same way): `localhost` can be slower than the 1 second connect timeout.
- **Worker** (SMS, invoice PDFs): `uv run celery -A app.workers.celery_app worker -P solo --loglevel=info`.
  The fake SMS provider's text, including the log in code, appears in this log.
- **Invoice PDFs**: Docker uses WeasyPrint. On Windows without its libraries, development falls back
  to an installed Chrome or Edge (`PDF_RENDERER`, `CHROME_PATH` in `.env`).

### Sellers and couriers

- `COURIERS_MODE=fake` (the default, and required by the tests): booking, tracking and labels work
  without calling anyone. `live` uses Pathao, Steadfast and RedX; production refuses `fake`.
  **The three real courier integrations have not been tested against the real services.**
- Courier booking, cancelling, webhooks and polling are Celery tasks, so the worker must run.
  Polling needs `celery beat` too (every 30 minutes).
- A webhook is accepted only with the secret set in `.env`. An empty secret accepts nothing.
- Until the admin screens exist, approve shops and products with:

```
uv run python -m scripts.review shop <slug> active        # or rejected / suspended --reason "..."
uv run python -m scripts.review product <slug> active     # or rejected --reason "..."
```

### Staff accounts and money

```
uv run python -m scripts.create_admin --phone 01XXXXXXXXX --name "Your Name"     # an admin
uv run python -m scripts.create_admin --phone 01XXXXXXXXX --role support --name "Helper"
uv run python -m scripts.create_admin --phone 01XXXXXXXXX --role pharmacist --name "Apa"
uv run python -m scripts.create_dev_admin   # development only: one admin, asks at the prompt
uv run python -m scripts.dev_totp           # development only: that admin's current 6 digit code
```

Staff sign in at the panel only, in two steps: password, then a code from an authenticator app (no
way to switch it off; the SMS test code never works for staff). `create_dev_admin` sets the app up
for you: it prints the secret and ten recovery codes once, and keeps the secret in
`var/dev-admin-totp.txt` (not in Git). Add the secret to the authenticator app on your phone, or use
`dev_totp`. The first run makes the Owner when there is none. Staff made with `create_admin` set the
app up at their first sign in; in the finished panel the owner invites them instead.

On a development computer the panel is at `/staff-desk` on the site (development only). Anywhere
else the link is private and random: `python -m scripts.show_admin_path` ([admin-access.md](../docs/admin-access.md)). `celery beat` runs the weekly payouts, the daily money job (lost entries, plan
renewals), the shop numbers and the payment jobs. Payouts and cash order refunds are paid by hand:
mark each with the bKash or bank reference. `RETURN_WINDOW_DAYS` and `MIN_PAYOUT_POISHA` are
placeholders until the owner confirms them. Commission is decided: `COMMISSION_RATE_BPS=1000` (10 %) for
every shop and product. `PLANS_ENABLED=false`: no plans are offered or charged, and no shop or plan rate
can be set or used (`app/core/commission.py`).

## Database

The local database, the roles (`freya_owner` for migrations, `freya_app` for the API and workers,
`freya_readonly` for reports) and the connection limits: [../docs/db-setup.md](../docs/db-setup.md).

## Staging and production

On one computer, `docker-compose.staging.yml` runs the whole stack built like production:
`cp .env.staging.example .env.staging`, fill in real values, then `make staging`.

Real hosts use `docker-compose.production.yml` (2 API containers, 1 worker, 1 beat, nginx,
Meilisearch; managed PostgreSQL and Redis; Cloudflare R2), deployed by `docker/deploy.sh` from the
GitHub workflow `deploy.yml` (staging first, production after approval). **None of this has been run
yet.** Steps: [docs/runbook.md](docs/runbook.md). What you must do first:
[docs/launch-checklist.md](docs/launch-checklist.md). Alerts: [docs/monitoring.md](docs/monitoring.md).

Outside development the app refuses to start with a placeholder or short `JWT_SECRET`, `DEV_FIXED_OTP`,
insecure cookies, CSRF off or CORS `*`; production also refuses fake couriers and local file storage.

## Test and check

```
make test        # pytest with coverage
make lint        # ruff check + ruff format --check
make typecheck   # mypy app
make security    # bandit + pip-audit
```

Load and flash sale tests: [scripts/loadtest](scripts/loadtest/README.md).

## Folder map

```
app/main.py        creates the app          app/core/         shared helpers (config, db, errors, money...)
app/api/           deps + v1 router         app/modules/      one folder per business area (see _template/)
app/integrations/  outside services         app/workers/      Celery app, schedules, tasks
app/templates/     sms, email, invoice      migrations/       Alembic
scripts/           seed, create_admin...    tests/            shared and cross module tests
docs/              architecture, modules, api, runbook...  docker/   Dockerfiles, nginx, deploy.sh
```

## Rules

1. `router.py` only handles HTTP. No SQL, no business rules.
2. Business rules live in `service.py`. Modules call each other only through `service.py`, never another module's `models.py` or `repository.py`.
3. All database queries live in `repository.py`.
4. Money is always an integer in poisha (1 BDT = 100 poisha). Never float.
5. Times are stored in UTC and shown in Asia/Dhaka.
6. Outside services only through `app/integrations` (interface + fake).
7. Slow work goes to a Celery task, never inside a request.
8. Every database change is an Alembic migration. Never edit a migration already on main.
9. Secrets only in environment variables.
10. New module: copy `_template/`, add it to `api/v1/router.py`, `migrations/env.py` and `docs/modules.md`.
