# Project Overview: Freya Trading

Purpose, stage, scope and constraints of the project. Product details are mostly undocumented; gaps are listed under [Open decisions](#open-decisions).

## Current stage

**Implemented:** a folders-only scaffold on branch `main` with a single "Initial commit". The only tracked file is `.gitignore`. There is no application, manifest, configuration, test or migration. See [folder.md](folder.md) for the tree.

## Purpose and users

Not documented in the repository. The project name is "Freya Trading"; the workspace directory is `FreeTrading`.

## Planned scope

**Planned** (from the owner's instructions, not from repository files):

- A web application with a Next.js frontend and a Python (FastAPI) backend/API, using PostgreSQL. See [tech-stack.md](tech-stack.md).
- A multi-company application (several companies in one system). See [architecture.md](architecture.md).
- Candidate modules: authentication, accounts, companies, employees, departments, designations. The owner described these in an earlier instruction as examples; scope is not confirmed in the repository.

Fingerprint attendance, points and leaderboard, WhatsApp, and a desktop agent were mentioned only as possible later features. They are **not** in the current phase unless a document says so.

## Constraints

- No confirmed runtime, hosting or deployment target.
- Secrets and `.env` files must never be committed (see `.gitignore` and [rules.md](rules.md)).

## Open decisions

- **Project identity:** an earlier scaffolding instruction called the product "Istiak Ads Management"; this documentation task calls it "Freya Trading". Decide the canonical name. It affects docs, package names, branding and the repository name.
- **Business domain and users:** what the product does, who uses it, and the main workflows.
- **Phase 1 scope:** which modules are in the current phase.

See [decisions.md](decisions.md) for the full list.
