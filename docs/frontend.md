# Frontend

Where frontend work belongs. The frontend is **Planned**: only empty directories exist under `frontend/` (see [folder.md](folder.md)). There is no entry point, routing, layout or component yet.

## Layout (directories Implemented, empty)

- `frontend/src/app/`: routing root. Use the App Router layout once Next.js is installed. (Proposed: this follows from the directory name.)
- `frontend/src/components/ui/`: shadcn/ui and other shared primitives.
- `frontend/src/components/layout/`: shell, navigation, page frames.
- `frontend/src/features/`: one folder per module, holding that module's components, hooks and types.
- `frontend/src/hooks/`, `frontend/src/types/`: code shared across features.
- `frontend/src/lib/api/`: the HTTP client for the Laravel API.
- `frontend/public/`: static assets. `frontend/tests/`: tests.

## Where a new page or feature goes (Proposed)

1. Add the route in `frontend/src/app/`.
2. Put feature-specific components, hooks and types in `frontend/src/features/<module>/`.
3. Promote code to `components/ui/`, `hooks/` or `types/` only when a second feature needs it.
4. Call the backend only through `frontend/src/lib/api/`.

## Open decisions

- Auth handling in the UI (depends on the backend auth choice in [architecture.md](architecture.md)).
- State management and data-fetching library.
- Form and validation library, and how backend validation errors are shown.
- Accessibility and error-state standards.
- Which modules get a `features/` folder in phase 1 ([decisions.md](decisions.md)).
