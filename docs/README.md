# Freya Trading Documentation

Index of the project documentation. The repository is currently a **folders-only scaffold**: directories exist, but there is no application code, manifest or configuration yet. These guides record what is verified, what is planned, and what still needs a decision.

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

## Not yet written

These guides are deferred until the repository gives them content: `setup.md`, `api.md`, `database.md`, `server.md`, `deployment.md`, `security.md`, `testing.md`, `integrations.md`, `contributing.md`, `troubleshooting.md`. Until then, API and database guidance is in [backend.md](backend.md), and testing locations are in [folder.md](folder.md).

## Maintenance

Update the relevant guide in the same change that alters structure, stack or conventions. Link to the guide that owns a rule instead of copying it. See [rules.md](rules.md).
