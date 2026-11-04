# Decisions Log

> Every significant decision, newest first. Short entries: what was decided, why, and what we gave up.
> Add an entry when you choose a library, change a rule, change hosting, or reverse an earlier decision.
> Never delete entries — mark them **Superseded by #N** instead.

## Template

```
### #N — Title (YYYY-MM-DD)
**Status:** Accepted | Superseded by #M | Proposed
**Decision:** …
**Why:** …
**Trade-offs:** …
**Revisit when:** …
```

---

### #12 — Fonts: Inter + Noto Sans Bengali (2026-11-04)
**Status:** Accepted
**Decision:** Inter for Latin text and numbers, Noto Sans Bengali for Bangla, both self-hosted.
**Why:** Both are clear on small screens, have the weights we need, and pair well in mixed EN/BN text.
Noto Sans Bengali handles conjuncts correctly.
**Trade-offs:** Two font families to load (kept small by subsetting and 4 weights each).
**Revisit when:** Brand guidelines specify fonts.

### #11 — Deep, matte light + dark themes with placeholder brand colors (2026-11-04)
**Status:** Accepted
**Decision:** Both themes from day one, deep low-saturation palette, tokens in `ui.md`.
Brand colors are placeholders (deep pine primary, deep matte red for sale).
**Why:** Owner requested deep and matte colors; final brand colors will come later.
**Trade-offs:** Every component must be tested in two themes.
**Revisit when:** Brand colors are delivered (only token values change).

### #10 — Seller revenue: subscription + commission (2026-11-04)
**Status:** Accepted
**Decision:** Monthly subscription plans plus per-category commission on completed items.
**Why:** Subscription gives predictable revenue; commission scales with seller success.
**Trade-offs:** More complex billing and payouts; Phase 1 subscription payments are marked paid manually.
**Revisit when:** Seller churn is high because of fixed fees.

### #9 — Couriers: manual + Steadfast, Pathao, RedX (2026-11-04)
**Status:** Accepted
**Decision:** One `CourierInterface` with four drivers; sellers pick a default, admin can override.
**Why:** Sellers already use different couriers; manual mode works on day one.
**Trade-offs:** Three integrations to maintain.

### #8 — Payments: COD only at launch (2026-11-04)
**Status:** Accepted
**Decision:** Phase 1 accepts Cash on Delivery only. Payment code sits behind `PaymentGatewayInterface`
so bKash, Nagad and SSLCommerz can be added in Phase 2.
**Why:** Matches Bangladeshi buyer trust and reduces launch scope.
**Trade-offs:** Fake-order risk (mitigated by OTP and COD limits); refunds go to points or manual transfer.

### #7 — Hosting: cPanel shared hosting (2026-11-04)
**Status:** Accepted, with conditions
**Decision:** Laravel on a cPanel subdomain; Next.js via cPanel "Setup Node.js App"; database queue + cron.
**Why:** Lower cost for launch.
**Trade-offs:** No Redis/Supervisor, limited CPU/RAM, builds done off-server. Needs Node 20+ support confirmed.
**Revisit when:** Any trigger in `server.md` §10 occurs.

### #6 — Languages: English default, Bangla second (2026-11-04)
**Status:** Accepted
**Decision:** `next-intl`, English without prefix, Bangla under `/bn`; admin English only;
translatable DB content as JSON.
**Why:** Owner's choice; English-only slugs keep URLs stable.

### #5 — Money stored as integer poisha (2026-11-04)
**Status:** Accepted
**Decision:** All amounts `BIGINT` poisha; percentages in basis points.
**Why:** No floating-point errors in commission and payout math.

### #4 — One parcel per seller per order (2026-11-04)
**Status:** Accepted
**Decision:** A multi-seller order splits into parcels, each with its own status, courier and delivery fee.
**Why:** Sellers ship from different locations; matches how couriers work.
**Trade-offs:** Customer pays a delivery fee per parcel (shown clearly in cart).

### #3 — Stack: Next.js 15 + Laravel 12 + MySQL 8 (2026-11-04)
**Status:** Accepted
**Decision:** Next.js App Router + TypeScript + Tailwind + Framer Motion frontend; Laravel REST API with
Sanctum; MySQL 8.
**Why:** Matches the team's existing Soft Loom stack and skills.

### #2 — Monorepo with `frontend/`, `backend/`, `docs/` (2026-11-04)
**Status:** Accepted
**Why:** API and UI changes ship together; docs live next to code.

### #1 — Project type: multi-vendor marketplace, Evaly as reference (2026-11-04)
**Status:** Accepted
**Decision:** Build Freya Trading as a multi-vendor marketplace, using Evaly's module set as the baseline and
fixing its observed weaknesses (online payment readiness, data hygiene, empty stores, missing filters/variants).
**Why:** Proven local UX patterns, clear scope.