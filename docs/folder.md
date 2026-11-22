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
backend/                      Laravel app (planned; no framework files yet)
  app/
    Models/
    Policies/
    Http/
      Controllers/Api/V1/     versioned API controllers
      Middleware/
      Requests/               validation (form requests)
      Resources/              API response shaping
  routes/
  database/
    migrations/
    seeders/
    factories/
  tests/
    Feature/
    Unit/
```

## Not created (Planned or undecided)

- `server/` for deployment assets: created only when deployment work is documented.
- `docs/api/`, `docs/database/`: created when there is content for them.
- `frontend/src/features/<module>/`: created per module once phase 1 scope is confirmed ([decisions.md](decisions.md)).
- Laravel's other standard folders (`config/`, `bootstrap/`, `storage/`, `public/`) will appear when Laravel is installed.

## Where new work belongs (Proposed)

| Task | Location |
| --- | --- |
| New page or route | `frontend/src/app/` ([frontend.md](frontend.md)) |
| Feature-specific UI and logic | `frontend/src/features/<module>/` |
| Reusable UI primitive | `frontend/src/components/ui/` |
| App shell, navigation | `frontend/src/components/layout/` |
| Frontend API call | `frontend/src/lib/api/` |
| New API endpoint | route in `backend/routes/`, controller in `backend/app/Http/Controllers/Api/V1/` ([backend.md](backend.md)) |
| Input validation | `backend/app/Http/Requests/` |
| Response format | `backend/app/Http/Resources/` |
| Table or column change | `backend/database/migrations/` |
| Test data | `backend/database/seeders/` and `factories/` |
| Backend tests | `backend/tests/Feature/` or `Unit/` |
| Frontend tests | `frontend/tests/` |
