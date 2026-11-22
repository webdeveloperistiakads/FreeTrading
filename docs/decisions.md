# Decisions

Confirmed decisions and the open decisions to settle before coding continues. Sources are the owner's instructions in this session unless noted.

## Confirmed

| Decision | Source |
| --- | --- |
| Separate `frontend/` and `backend/` roots; the API lives inside Laravel under `Api/V1`. | Directory scaffold created at the owner's request |
| Planned stack: Next.js, Tailwind CSS, shadcn/ui, Laravel, PostgreSQL. | Owner's instructions; see [tech-stack.md](tech-stack.md) |
| Secrets and `.env` files are not committed. | `.gitignore` |

## Open

| # | Decision | Affects |
| --- | --- | --- |
| 1 | Canonical project name: "Freya Trading" or "Istiak Ads Management" (used in an earlier instruction). | Docs, package names, branding ([project.md](project.md)) |
| 2 | Business domain, users and main workflows. | Everything |
| 3 | Phase 1 modules (authentication, accounts, companies, employees, departments, designations?). | `features/` folders, migrations |
| 4 | Multi-company isolation strategy. | Migrations, models, policies ([architecture.md](architecture.md)) |
| 5 | Frontend-to-backend authentication (cookie session or token). | Both apps |
| 6 | Package managers, Node and PHP versions, lint and test tooling. | Setup, CI ([tech-stack.md](tech-stack.md)) |
| 7 | Hosting and deployment (`.gitignore` hints at Vercel for the frontend). | `server/`, deployment docs |
| 8 | UI language(s), locale, currency and time zone. | ([lang.md](lang.md)) |
| 9 | Whether `.gitignore` references to `/doc/assets/homepage-release/` are intended; the repo uses `docs/`. | Documentation layout |
| 10 | Branching, commit and review practices. | A future `contributing.md` |
