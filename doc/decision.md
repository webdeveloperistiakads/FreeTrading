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

### #22 — Vercel for previews, cPanel for production (2026-11-05)
**Status:** Accepted. Release decisions #19–#21 remain in [decisions.md](decisions.md).
**Decision:** Use Vercel Git previews with Root Directory `frontend`, Node 20/22, mock data and
three noindex controls: robots.txt, inherited robots metadata and the X-Robots-Tag header.
Keep cPanel production at `https://freyatradingbd.com` with standalone output and unoptimized images.
One origin helper prefers NEXT_PUBLIC_SITE_URL, then the automatic VERCEL_URL, then localhost.
Revalidation stays closed with 401 when no server secret is configured.
**Why:** Review branches online without changing production hosting or allowing preview indexing.
**Trade-offs:** Environment settings require separate Preview/Production scopes and fresh builds.
There is no vercel.json, Vercel CLI requirement, new dependency or committed SWC workaround.
**Revisit when:** Production hosting changes or real raster product imagery requires optimisation.

### #18 — Home tabs and extra feed pages load on demand (2026-11-04)
**Status:** Accepted
**Decision:** Only the first best-seller tab ships in the page. Other tabs and "Load more" fetch through
`lib/api-client` and render with a lazily imported client `ProductCard`.
**Why:** Hidden panels were half of the page payload, and the budget targets cheap phones.
**Trade-offs:** The first switch to a tab needs a request, so it shows a loading state on slow networks.
**Revisit when:** TanStack Query arrives; these calls should move into query hooks with caching.

### #17 — TanStack Query not installed yet (2026-11-04)
**Status:** Accepted, temporary
**Decision:** `frontend.md` lists TanStack Query, but the homepage has no user data and no server mutations
(guest cart is local), so it is not installed. React Hook Form, Zod and date-fns are also deferred.
**Why:** About 12 KB of first-load JS with nothing to do on this page.
**Revisit when:** The first page with server state is built.

### #16 — Placeholder images are SVG, so sharp is not needed yet (2026-11-04)
**Status:** Superseded by [#19 in decisions.md](decisions.md)
**Decision:** Mock product, category and banner images are SVG, and banner text is outlined so Bengali
conjuncts render the same on every phone. `next/image` serves SVG files without optimising them, so
`images.unoptimized` stays off and the `sharp` decision from `server.md` §5 waits for real photos.
**Trade-offs:** Whether `sharp` runs on the host is still untested.
**Revisit when:** The first real product image goes live.

### #15 — `next-intl` locale detection replaced by a cookie check (2026-11-04)
**Status:** Accepted
**Decision:** `localeDetection` is off. `middleware.ts` applies the `NEXT_LOCALE` cookie itself.
**Why:** `lang.md` §2 rules out Accept-Language negotiation, and next-intl has no option for cookie-only.

### #14 — Tailwind CSS 3.4 (2026-11-04)
**Status:** Accepted
**Decision:** Tailwind 3.4, not 4.
**Why:** `folder.md` specifies `tailwind.config.ts`, which is v3's native setup; v4 would need a compatibility
layer for it.
**Revisit when:** The design system is stable enough to move tokens to CSS-first config.

### #13 — Homepage dependencies (2026-11-04)
**Status:** Accepted
**Decision:** Installed from the `frontend.md` stack: `next-intl`, `next-themes`, `framer-motion`, `zustand`,
`embla-carousel-react`, `sonner`, `lucide-react`, Tailwind, Vitest. Inter and Noto Sans Bengali files were
copied from Fontsource, so no font package is a dependency. No dependency outside the documented stack.
TypeScript is pinned to 5.x because Next 15 is not tested against 7.x. Embla's autoplay plugin was not added;
a timer in `hero-slider.tsx` does the job (`rules.md` §9.2).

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