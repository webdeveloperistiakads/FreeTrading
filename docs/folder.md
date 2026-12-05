# Folder Guide

The verified directory tree and where new work belongs. Every directory below is **Implemented** but **empty** (no files), except where noted.

## Verified tree

```text
.gitignore                    (only tracked file before docs/)
docs/                         documentation (this folder)
frontend/                     Next.js app (planned; no manifest yet)
  public/                     static assets
  tests/                      frontend tests
  src/
    app/                      routing root
    components/
      ui/                     shared UI primitives
      layout/                 shell, navigation, page frames
    features/                 feature modules (no module folders yet)
    hooks/                    shared React hooks
    lib/api/                  frontend HTTP client code
    types/                    shared TypeScript types
backend/                      Python API (FastAPI), see backend/README.md
  app/
    main.py                   app factory, /health
    api/                      deps and the /api/v1 router
    core/                     config, database, errors, logging, money, pagination
    modules/                  one folder per business area (+ _template/)
    integrations/             sms, couriers, payments, storage, email, search
    workers/                  Celery app, schedules, tasks
    templates/                sms, email, invoice
  migrations/                 Alembic
  scripts/                    seed, create_admin, import_locations
  tests/                      shared and cross module tests
  docs/                       backend documentation
  docker/                     Dockerfiles and nginx.conf
```

## Not created (Planned or undecided)

- `server/` for deployment assets: created only when deployment work is documented.
- `docs/api/`, `docs/database/`: created when there is content for them.
- `frontend/src/features/<module>/`: created per module once phase 1 scope is confirmed ([decisions.md](decisions.md)).

## Where new work belongs (Proposed)

| Task | Location |
| --- | --- |
| New page or route | `frontend/src/app/` ([frontend.md](frontend.md)) |
| Feature-specific UI and logic | `frontend/src/features/<module>/` |
| Reusable UI primitive | `frontend/src/components/ui/` |
| App shell, navigation | `frontend/src/components/layout/` |
| Frontend API call | `frontend/src/lib/api/` |
| New API endpoint | `router.py` and `service.py` in the module under `backend/app/modules/` ([backend.md](backend.md)) |
| Input validation | `schemas.py` in the module |
| Response format | `schemas.py` in the module |
| Table or column change | `backend/migrations/` (Alembic) |
| Test data | `backend/scripts/seed.py` and `backend/tests/factories/` |
| Backend tests | `tests/` inside the module, or `backend/tests/` for cross module tests |
| Frontend tests | `frontend/tests/` |
