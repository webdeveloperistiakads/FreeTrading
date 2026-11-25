# Architecture

Application boundaries and request flow. Nothing here is implemented yet: the whole architecture is **Planned**, derived from the owner's stack and directory choices.

## Components (Planned)

| Component | Location | Responsibility |
| --- | --- | --- |
| Frontend | `frontend/` | Next.js UI; calls the backend over HTTP. |
| Backend / API | `backend/` | Python (FastAPI); owns business logic, authorization and data access. |
| Database | PostgreSQL 16, schema via `backend/migrations/` (Alembic) | Persistent data. |

The API lives in `backend/app/` under `/api/v1`, one folder per module in `backend/app/modules/`. The frontend must not access the database directly.

## Typical request flow (Proposed)

1. A user action in `frontend/src/` calls a client function in `frontend/src/lib/api/`.
2. The request reaches a module `router.py`, passes middleware, and is validated by a Pydantic schema.
3. The module `service.py` applies authorization and business rules; `repository.py` reads or writes the database.
4. A schema shapes the JSON response, which the frontend renders. Slow work goes to a Celery task.

## Multi-company boundary (Planned)

The product is planned as multi-company. How tenants are isolated (a company column on shared tables, separate schemas, or separate databases) is an **Open decision** affecting migrations, models, policies and authentication. See [decisions.md](decisions.md).

## Not yet decided

- Authentication mechanism between frontend and backend (cookie session or token).
- Hosting topology and whether frontend and backend share a domain.
- Hosting for Celery workers (Redis broker is chosen).
