# Repository Rules

Rules for developers and coding agents working in this repository. It is a scaffold, so most rules are **Proposed** until the owner confirms them.

## Confirmed rules

These come from the owner's instructions or the repository itself.

- **Secrets:** `.env` and `.env.*` are git-ignored; only `.env.example` and `.env.vercel.example` may be committed (see `.gitignore`). Never put credentials, tokens or private keys in code, docs or examples.
- **Generated output:** `node_modules/`, `.next/`, `out/`, `release/`, `npm-cache/`, `*.zip`, `*.log` and `*.tsbuildinfo` are ignored. Do not commit them.
- **Empty directories:** Git does not track them. A directory in [folder.md](folder.md) exists locally until a tracked file is added.
- **Scope discipline:** do not add features, modules or integrations that are not documented as in scope (see [project.md](project.md)).

## Proposed conventions

- **Read first:** read `AGENTS.md` / `CLAUDE.md` (none exist yet) and the relevant guide in this folder before editing.
- **Preserve work:** check `git status` first; do not overwrite, move or delete existing edits.
- **Ownership:** frontend code lives under `frontend/`, backend and database code under `backend/`. Place files per [folder.md](folder.md); do not create parallel roots such as `api/` or `infra/` for the same purpose.
- **Naming:** follow framework conventions. Python: PEP 8, snake_case modules and functions, PascalCase classes. Next.js: see [frontend.md](frontend.md).
- **Dependencies:** add dependencies only when a feature needs them, through the package manager in use, and record notable choices in [decisions.md](decisions.md).
- **Validation:** once tooling exists, run the project's tests and linters before finishing a change. Commands are not defined yet; see [tech-stack.md](tech-stack.md).
- **Documentation:** update the owning guide in the same change that alters structure, stack or conventions; link rather than copy.
- **Multi-company data:** every company-owned record should be scoped to its company. See [architecture.md](architecture.md).
