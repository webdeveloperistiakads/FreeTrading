# Architecture

How the parts fit together. The backend's own rules are in
[backend/docs/architecture.md](../backend/docs/architecture.md).

## Components

| Component | Location | Responsibility |
| --- | --- | --- |
| Website | `frontend/` | Next.js: shop, Seller Center, staff panel. Talks to the API only. |
| API | `backend/app/` under `/api/v1` | FastAPI: business rules, authorization, data access. |
| Worker and beat | `backend/app/workers/` | Celery: SMS, email, couriers, PDFs, payouts, search indexing, timed jobs. |
| Database | PostgreSQL 16 | Schema through `backend/migrations/` (Alembic) only. |
| Redis | Redis 7 | Login codes, rate limits, cache, job queue. |
| Search | Meilisearch | In development an in-memory stand-in. |
| Files | S3 or Cloudflare R2 | Public pictures and private documents in separate buckets. |

## Request flow

1. A page calls a function in `frontend/src/lib/api/` (types generated from the API's OpenAPI schema).
2. The API checks the login cookie, the CSRF header and the role, and validates the request.
3. The module's `service.py` applies the rules; `repository.py` reads or writes the database.
4. Slow work is queued as a Celery task after the transaction commits.

## Login

The API sets httpOnly cookies (access 15 minutes, refresh 30 days, rotated). Nothing secret is kept in
browser storage. The website and API share a parent domain.

## Hosting

Planned, not set up: API containers behind nginx on one host per environment, managed PostgreSQL and
Redis, R2, the website on its own host. See [backend/docs/runbook.md](../backend/docs/runbook.md).

## Not decided

Whether the product serves several companies (tenant isolation). Today it serves one marketplace
with many sellers. See [decisions.md](decisions.md).
