# Backend

The Python API in `backend/`. Status: **Implemented** through Phase 10 (not deployed; no real SMS gateway is connected yet, email is not written, and online payments are switched off and untested against the real companies, see [backend-status.md](backend-status.md)). Full details live in `backend/README.md` and `backend/docs/` (architecture, modules, api, runbook, monitoring, launch checklist).

## Layers

| Concern | Location |
| --- | --- |
| App entry, middleware, health | `backend/app/main.py` |
| HTTP routing (`/api/v1`), shared dependencies | `backend/app/api/` |
| Shared building blocks (config, database, errors, logging, money, pagination) | `backend/app/core/` |
| Business areas, one folder each (router, schemas, models, repository, service) | `backend/app/modules/` |
| Outside services behind interfaces (SMS, couriers, payments, storage, email, search) | `backend/app/integrations/` |
| Background jobs (Celery) | `backend/app/workers/` |
| Database migrations (Alembic) | `backend/migrations/` |
| Tests | `backend/tests/` and `tests/` inside each module |

## Rules

Router handles HTTP only; business rules live in `service.py`; queries live in `repository.py`; modules call each other only through `service.py`; money is an integer in poisha; times are UTC; slow work goes to Celery; every database change is an Alembic migration. See `backend/docs/architecture.md`.

## Adding a backend feature

1. Pick the module in `backend/app/modules/` (or copy `_template/` for a new one and register it).
2. Add models in `models.py`, then create a migration: `make migration name=...`.
3. Add queries to `repository.py`, rules to `service.py`, schemas to `schemas.py`, endpoints to `router.py`.
4. Add tests in the module's `tests/`.

## Database

PostgreSQL 16, accessed through async SQLAlchemy 2 with Alembic migrations. Schema changes go through migrations only.

## Open decisions

Multi-company data model and tenant isolation. See [decisions.md](decisions.md).
