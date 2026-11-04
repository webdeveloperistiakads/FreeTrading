# Git Workflow

> How code moves from a laptop to production. Keep it simple: one main branch, short-lived feature branches,
> pull requests for everything.

---

## 1. Branches

| Branch | Purpose | Deploys to |
| --- | --- | --- |
| `main` | Always releasable. Protected: no direct pushes, PR + passing checks required | Production (manual trigger) |
| `staging` | Optional: what is on the staging server for testing | Staging |
| `feat/<area>-<short-name>` | New feature, e.g. `feat/cart-guest-merge` | — |
| `fix/<area>-<short-name>` | Bug fix, e.g. `fix/checkout-zone-fee` | — |
| `chore/<name>` | Tooling, dependencies, config | — |
| `docs/<name>` | Docs-only changes | — |
| `hotfix/<name>` | Urgent production fix, branched from `main` | Production after review |

Branch from `main`, keep branches small (ideally merged within 1–3 days), rebase on `main` before opening a PR.

---

## 2. Commit messages (Conventional Commits)

```
<type>(<scope>): <what changed, imperative, lowercase>

<optional body: why, not how>
```

| Type | Use |
| --- | --- |
| `feat` | New user-facing behaviour |
| `fix` | Bug fix |
| `refactor` | Code change with no behaviour change |
| `perf` | Performance improvement |
| `test` | Tests only |
| `docs` | Docs only |
| `style` | Formatting only |
| `chore` | Build, deps, config |
| `db` | Migration-only change |

Scopes: `storefront`, `cart`, `checkout`, `account`, `seller`, `admin`, `api`, `db`, `courier`, `sms`, `i18n`,
`ui`, `seo`, `infra`, `docs`.

Examples:
- `feat(checkout): add idempotency key to place order`
- `fix(seller): prevent staff from editing payout details`
- `db(orders): add idempotency_key unique index`

---

## 3. Pull requests

### Template (`.github/pull_request_template.md`)

```markdown
## What
<!-- one or two sentences -->

## Why
<!-- link to task / issue -->

## How to test
1.
2.

## Screenshots (UI changes)
<!-- mobile + desktop, light + dark; Bangla if text changed -->

## Checklist
- [ ] Docs updated (which: …)
- [ ] Translations added (en + bn)
- [ ] Tests added / updated
- [ ] Migration is backward compatible (or two-step plan noted)
- [ ] No secrets or real customer data
```

### Rules
- One topic per PR; aim for < 400 changed lines (excluding lock files and generated files).
- At least one approval. The author does not merge their own PR without review, except docs typo fixes.
- Squash-merge into `main`; the squash message follows Conventional Commits.
- Delete the branch after merging.

---

## 4. Checks before merge (CI or local)

| Frontend | Backend |
| --- | --- |
| `npm run lint` | `vendor/bin/pint --test` |
| `npm run typecheck` | `vendor/bin/phpstan analyse` |
| `npm run test` | `php artisan test` |
| `npm run i18n:check` | `php artisan migrate --pretend` (review SQL) |
| `npm run build` | — |

E2E (Playwright) runs before each release, not on every PR.

---

## 5. Releases

1. Merge the PRs for the release into `main`.
2. Update `CHANGELOG.md` (root) with the date and a short list of changes.
3. Tag: `vYYYY.MM.DD` (e.g. `v2026.11.20`); multiple releases in a day add `.2`.
4. Deploy backend, then frontend (see `server.md` §4–5). Backend first because the API is
   backward compatible within `v1`.
5. Run the smoke test: home loads, product loads, add to cart, place COD order on a test account,
   seller sees it, admin sees it.
6. If something breaks: roll back (symlink switch) first, investigate second.

### Release windows
Deploy on Sunday–Wednesday, before 3 PM Dhaka time. **No deploys** during major campaigns (Eid, 11.11,
year-end sales) except hotfixes.

---

## 6. Hotfixes

1. Branch `hotfix/<name>` from `main`.
2. Minimal fix + test.
3. PR with "HOTFIX" in the title, one quick review.
4. Deploy, tag, and note in `CHANGELOG.md`.

---

## 7. What never goes into Git

- `.env`, `.env.local`, any key or password
- `vendor/`, `node_modules/`, `.next/`, `storage/` contents, `public/storage`
- Database dumps, customer exports, seller documents
- Large binary files (> 2 MB) — use storage, not the repo

If a secret is committed by mistake: **rotate it immediately**, then remove it from history.