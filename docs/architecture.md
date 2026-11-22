# Architecture

Application boundaries and request flow. Nothing here is implemented yet: the whole architecture is **Planned**, derived from the owner's stack and directory choices.

## Components (Planned)

| Component | Location | Responsibility |
| --- | --- | --- |
| Frontend | `frontend/` | Next.js UI; calls the backend over HTTP. |
| Backend / API | `backend/` | Laravel; owns business logic, authorization and data access. |
| Database | PostgreSQL, schema via `backend/database/migrations/` | Persistent data. |

The API lives inside Laravel (`backend/app/Http/Controllers/Api/V1/`), not in a separate service. The frontend must not access the database directly.

## Typical request flow (Proposed)

1. A user action in `frontend/src/` calls a client function in `frontend/src/lib/api/`.
2. The request reaches a route in `backend/routes/`, passes middleware, and is validated by a form request.
3. A controller applies authorization (policy) and runs business logic, reading or writing models.
4. A resource shapes the JSON response, which the frontend renders.

## Multi-company boundary (Planned)

The product is planned as multi-company. How tenants are isolated (a company column on shared tables, separate schemas, or separate databases) is an **Open decision** affecting migrations, models, policies and authentication. See [decisions.md](decisions.md).

## Not yet decided

- Authentication mechanism between frontend and backend (cookie session or token).
- Hosting topology and whether frontend and backend share a domain.
- Background jobs and queues.
