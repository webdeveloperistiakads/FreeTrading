# Freya Trading Documentation

Index of the project documentation. The website and the API are built (backend Phase 10); nothing is deployed. Some older guides below were written before the code existed: where they differ from `backend/docs/`, the backend docs are right.

## Status labels

| Label | Meaning |
| --- | --- |
| **Implemented** | The workspace contains evidence it exists. |
| **Planned** | Project materials or the owner's instructions describe it, but it does not exist yet. |
| **Proposed** | A suggested convention with no confirmed rule. |
| **Open decision** | Evidence is missing or conflicts; the answer affects implementation. |

## Reading order

1. [project.md](project.md): purpose, stage, scope and constraints. Start here.
2. [rules.md](rules.md): rules for developers and coding agents. Read before changing anything.
3. [folder.md](folder.md): the verified directory tree and where new work belongs.
4. [architecture.md](architecture.md): application boundaries and how a request flows.
5. [tech-stack.md](tech-stack.md): planned languages, frameworks and tooling.
6. [frontend.md](frontend.md): where frontend work goes and which frontend choices are open.
7. [backend.md](backend.md): where backend, API and database work goes.
8. [lang.md](lang.md): language conventions for docs, code and user-facing text.
9. [decisions.md](decisions.md): confirmed decisions and the open decisions to settle before coding.

## Running and launching

- [db-setup.md](db-setup.md): the local database, its three roles and the connection limits.
- [db-audit.md](db-audit.md): the schema check (`scripts/db_audit.py`) and its findings.
- [db-integrity.md](db-integrity.md): what the database enforces, ON DELETE rules, concurrency test.
- [db-performance.md](db-performance.md): query times on a large database, load tests and risks.
- [db-pooling.md](db-pooling.md): what PgBouncer needs, and how to test it.
- [admin-access.md](admin-access.md): for the owner: the private admin link, and what to do if locked out.
- [STATUS.md](STATUS.md): for the owner: what is built, tested and missing, and what to decide.
- [hosting-guide.md](hosting-guide.md): the owner's step by step guide to setting up the server.
- [loadtest.md](loadtest.md): the login timing check on the launch server.
- [flash-sale-notes.md](flash-sale-notes.md): why buyers wait in a flash sale.
- [backend-status.md](backend-status.md): what is built, what is still a stand-in, what was never tested.
- [../backend/docs/api.md](../backend/docs/api.md) and [modules.md](../backend/docs/modules.md): endpoints and modules.
- [../backend/docs/runbook.md](../backend/docs/runbook.md): deploy, rollback, restore, secrets, outages.
- [../backend/docs/payments.md](../backend/docs/payments.md): online payments, switched off.
- [../backend/docs/monitoring.md](../backend/docs/monitoring.md): health pages, metrics, alerts and the monthly review.
- [../backend/docs/launch-checklist.md](../backend/docs/launch-checklist.md): what the owner must do before launch.
- [deploy-notes.md](deploy-notes.md): the settings of both apps.

## Maintenance

Update the relevant guide in the same change that alters structure, stack or conventions. Link to the guide that owns a rule instead of copying it. See [rules.md](rules.md).
