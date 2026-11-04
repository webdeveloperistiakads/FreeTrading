# Rules

> Non-negotiable rules for every developer **and every AI coding assistant** (Antigravity, Claude, Cursor,
> Copilot…) working on this project. If a rule blocks you, raise it — don't silently break it.

---

## 0. For AI assistants — read first

1. Before writing code, read `project.md`, this file, and the doc for the layer you are touching
   (`frontend.md`, `backend.md`, `api.md`, `db.md`, `ui.md`, `lang.md`).
2. **Do not invent** endpoints, tables, columns, tokens, or translation keys. If something you need is not in
   the docs, stop and ask, or propose the doc change first.
3. Follow the folder placement tables in `folder-structure.md` exactly.
4. Make the smallest change that solves the task. Do not refactor, rename or "clean up" unrelated code.
5. When you change behaviour, update the matching doc in the same change and say which doc you updated.
6. Never add a dependency without asking. Never upgrade a major version on your own.
7. Never put secrets, real phone numbers, or real customer data in code, tests, docs or commits.
8. After finishing, list: files changed, docs updated, how to test, anything left undone.

---

## 1. General

- English for code, comments, commit messages and docs. Bangla only in translation files and content.
- Write code a new developer can read: clear names over clever tricks.
- Comments explain **why**, not what. Remove commented-out code.
- No `TODO` without an owner and a reason: `// TODO(bayazid): remove after Phase 2 payments`.
- No magic numbers or strings: use enums, constants, or `settings()`.
- Dates and times: store UTC, show `Asia/Dhaka`.
- Money: integers in poisha, formatted only by `lib/format.money()` (frontend) or `Money` (backend).

---

## 2. Frontend rules

1. TypeScript `strict`; no `any`, no `@ts-ignore` (use `@ts-expect-error` with a reason if unavoidable).
2. Server Components by default. `'use client'` only on the smallest interactive leaf.
3. All API calls through `lib/api-client.ts`. Never `fetch` a raw URL in a component.
4. No user-visible text in components — use `next-intl` keys in both `en` and `bn`.
5. No raw colors, font sizes, radii or shadows — use tokens from `ui.md` / Tailwind theme.
6. Every image via `next/image` with `alt` and `sizes`.
7. Filters, sort and pagination live in the URL.
8. Forms: React Hook Form + Zod; API 422 errors mapped back to fields.
9. Every data route has `loading.tsx` and `error.tsx`.
10. Must work in light + dark, English + Bangla, 360 px + 1440 px, keyboard only.
11. No default exports except Next.js page/layout files.
12. Components ≤ ~200 lines; split when bigger.

## 3. Backend rules

1. Controllers are thin: validate (FormRequest) → call one Action → return Resource.
2. All writes that touch more than one table run inside `DB::transaction()` in an Action.
3. Never return a Model directly; always an API Resource.
4. Never trust IDs that scope ownership from the request body (`store_id`, `user_id`) — take them from the
   authenticated user.
5. Every status change goes through the enum's allowed transitions and writes a history row.
6. Side effects (SMS, email, courier, revalidation) run in Listeners/Jobs, not inside the Action's
   transaction. OTP SMS is the only synchronous send.
7. Jobs and webhooks must be idempotent.
8. Third-party services only through their interface in `Services/`; tests use fakes.
9. Use Eloquent eager loading; any listing endpoint must be N+1-free (Laravel `preventLazyLoading` is on in
   non-production).
10. Errors return the envelope and `code` from `api.md`.
11. `php artisan pint` and Larastan pass before commit.

## 4. Database rules

1. Schema changes only through migrations; never edit a migration that has run in production.
2. Destructive changes (drop column/table, rename) happen in **two releases**: first stop using it, then
   drop it in a later release.
3. Every foreign key and every filtered/sorted column is indexed.
4. Translatable text uses JSON `{en, bn}`; money uses `BIGINT` poisha; status uses `VARCHAR` + PHP enum.
5. Update `db.md` in the same commit.

## 5. API rules

1. Endpoints, request fields and response shapes must match `api.md`; update it in the same commit.
2. Additive changes only within `v1`. Removing/renaming a field is a breaking change → discuss first.
3. Lists are always paginated.
4. Public endpoints never expose: seller documents, payout details, customer phone numbers (except to the
   seller of that parcel), internal notes, cost/commission data.

## 6. Security rules (details in `security.md`)

1. No secrets in git. `.env.example` has dummy values only.
2. Validate and authorize every request; sanitise all HTML from sellers/admins.
3. Rate-limit OTP, login, tracking and checkout.
4. Seller documents on the private disk, served only via short-lived signed URLs to admins.
5. `APP_DEBUG=false` in production, always.

## 7. Testing rules

1. New endpoint → feature test (success, validation error, forbidden).
2. New calculation (fees, commission, payouts, points) → unit tests with edge cases.
3. Bug fix → a test that fails before the fix.
4. Critical E2E flows (browse → COD order; seller confirm → ship; admin approve seller) pass before release.

## 8. Git rules (details in `git-workflow.md`)

1. Never commit directly to `main`.
2. One topic per branch and per PR.
3. Conventional commit messages: `feat(cart): merge guest cart on login`.
4. PRs need a short description, screenshots for UI changes (light + dark, mobile), and the docs-updated box ticked.

## 9. Performance rules

1. Meet the budgets in `frontend.md` §10. A PR that breaks a budget needs a reason in the description.
2. Don't load a library for something a few lines of code can do.
3. Cache public data as described in `backend.md` §9; never cache user-specific data.

## 10. Definition of done

A task is done only when:

- [ ] It works as described, including empty, loading and error states
- [ ] Light/dark, EN/BN, mobile/desktop checked
- [ ] Tests added and passing; lint/format pass
- [ ] Related docs updated
- [ ] No console errors or Laravel log errors
- [ ] Reviewed and merged via PR