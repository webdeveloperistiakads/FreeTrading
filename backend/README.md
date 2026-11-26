# Freya Trading API

The Python backend for Freya Trading. Frontend: [`../frontend`](../frontend) (Next.js).
Phase 1 (foundation) is built: settings, database, errors, logging, Sentry, rate limit, cache,
idempotency, events, the foundation tables, and the public `/api/v1/locations` endpoints. Business
logic arrives phase by phase (see `docs/architecture.md`).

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
uv run uvicorn app.main:app --reload --port 8010   # same as: make run
```

Redis, Meilisearch and MinIO are optional here. The app starts without them, `/health/ready`
reports them as `down` (and returns 503 while Redis or the database is down), the fake SMS, email
and courier providers still work, and the tests use fakes. Without `make`, run the commands from
the `Makefile` directly (for example `uv run pytest`).

## Staging

`docker-compose.staging.yml` runs the same services built like production, with nginx in front and
migrations run first: `cp .env.staging.example .env.staging`, fill in real values, then `make staging`.
Staging refuses to start with the placeholder `JWT_SECRET` or with `DEV_FIXED_OTP` set.

## Test and check

```
make test        # pytest with coverage
make lint        # ruff check + ruff format --check
make typecheck   # mypy app
```

## Folder map

```
app/main.py        creates the app          app/core/         shared helpers (config, db, errors, money...)
app/api/           deps + v1 router         app/modules/      one folder per business area (see _template/)
app/integrations/  outside services         app/workers/      Celery app, schedules, tasks
app/templates/     sms, email, invoice      migrations/       Alembic
scripts/           seed, create_admin...    tests/            shared and cross module tests
docs/              architecture, modules, api, runbook     docker/   Dockerfiles and nginx.conf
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
