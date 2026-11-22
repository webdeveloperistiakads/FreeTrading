# Backend

Where backend, API and database work belongs. The backend is **Planned**: only empty directories exist under `backend/` (see [folder.md](folder.md)). Laravel is not installed, so there is no entry point, route file, migration or test.

## Layers (directories Implemented, empty)

| Concern | Location |
| --- | --- |
| Routes | `backend/routes/` |
| API controllers (v1) | `backend/app/Http/Controllers/Api/V1/` |
| Request validation | `backend/app/Http/Requests/` |
| Response shaping | `backend/app/Http/Resources/` |
| Middleware | `backend/app/Http/Middleware/` |
| Authorization | `backend/app/Policies/` |
| Data models | `backend/app/Models/` |
| Migrations, seeders, factories | `backend/database/migrations/`, `seeders/`, `factories/` |
| Tests | `backend/tests/Feature/`, `backend/tests/Unit/` |

The `Api/V1` folder reflects the owner's choice of a versioned API under Laravel. Authentication, pagination and error format for the API are undecided.

## Adding a backend feature (Proposed)

1. Migration in `backend/database/migrations/`, plus a model in `backend/app/Models/`.
2. Form request for validation and a policy for authorization.
3. Controller in `Api/V1/`, a resource for the response, and a route in `backend/routes/`.
4. Feature tests in `backend/tests/Feature/`; unit tests in `Unit/` for isolated logic.
5. Keep thin controllers. Add a `backend/app/Services/` folder (not created) only if business logic outgrows controllers and models.

## Database

PostgreSQL is **Planned**. Schema changes go through migrations only. Seed data and factories belong in `backend/database/`. Tenant isolation is an open decision ([architecture.md](architecture.md)).

## Open decisions

API authentication, error and pagination conventions, queue and job use, and the multi-company data model. See [decisions.md](decisions.md).
