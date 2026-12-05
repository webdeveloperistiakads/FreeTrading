# Freya Trading storefront (frontend)

Customer-facing storefront for Freya Trading (public address: the SITE_URL setting). Next.js 15 (App Router), TypeScript, Tailwind CSS v4, Zustand, react-hook-form + zod, Phosphor icons, Plus Jakarta Sans. It reads from the API in `backend/` (`NEXT_PUBLIC_API_URL`); what is still built in is listed in [docs/backend-status.md](../docs/backend-status.md).

## Run it

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000, with the API running on http://localhost:8010
```

Node.js 22.12 or newer is needed. Other commands (all from `frontend/`): `npm run build`, `npm test` (Vitest), `npm run lint`, `npm run typecheck`, `npm run api:types` (with the API running).

Verification scripts (build into `.next-check`, so they never clash with `npm run dev`):

```bash
NEXT_DIST_DIR=.next-check npx next build
NEXT_DIST_DIR=.next-check node scripts/check-routes.mjs    # every route must return 200, then crawls home + footer links
NEXT_DIST_DIR=.next-check node scripts/screenshots.mjs     # 1440px and 390px screenshots into /screenshots
```

```bash
node scripts/verify-motion.mjs http://localhost:3200       # 31 checks on the animations + video and screenshots in /screenshots/animations
node scripts/measure-theme-switch.mjs http://localhost:3200 # frame times while switching theme (smoothness)
```

Do not run `next build` while `npm run dev` is running without `NEXT_DIST_DIR`: both write to `.next` and corrupt each other.

## Folders

| Path | What it holds |
| --- | --- |
| `src/app/(store)` | Pages with the full header, category nav, footer and AI widget |
| `src/app/(product)` | Product page (compact footer) |
| `src/app/(checkout)` | Checkout and order-placed pages (minimal header) |
| `src/app/(landing)` | Ad landing pages (`/lp/[slug]`) |
| `src/components` | `ui` (kit), `layout`, `product`, `checkout`, `order`, `account`, `ai`, `landing`, `home` |
| `src/lib/api` | **The data contract.** Components call only these functions |
| `src/lib/pricing.ts` | Delivery fees, parcels, vouchers, flash-sale rules (unit-tested) |
| `src/config/site.ts` | Placeholders and site constants |
| `messages/en.json` | UI copy (English only) |
| `content/pages.ts` | Text of the static pages (help, terms, ...) |
| `mock/` | Demo data for a site built without an API, plus the medicine list and landing page text |
| `public/images`, `public/brand` | Temporary photos and the logo/favicon |

## Editing things

- **Copy:** `messages/en.json` (UI), `src/lib/content/` (footer and help pages; footer pages are then edited in Admin > Marketing), `mock/content.ts` (landing pages).
- **Company contacts** (hotline, emails, DBID, address): the backend's `COMPANY_*` settings, read from `GET /site-info`; page texts hold `{COMPANY_...}` tokens (`src/lib/company.ts`). Without an API those lines are hidden.
- **Other placeholders**: `src/config/site.ts`. `FREE_DELIVERY_THRESHOLD` is `null` until the client confirms the amount.
- **Products, sellers, categories:** managed in the Seller Center and Admin (the files in `mock/` are demo data only).
- **Prices:** always render with `<Money amount={...} />` so the ৳ uses the right font.
- **Landing pages:** add an entry to `landingPages` in `mock/content.ts`.

## Motion

Only `transform` and `opacity` are animated, and `prefers-reduced-motion` turns movement off. Page transitions use the View Transitions API through `next-view-transitions` (rules in `src/app/globals.css`, page types in `src/components/ui/nav-markers.tsx`). The first-visit truck loader (`components/loading/SplashLoader.tsx`, plain CSS) is skipped for bots and automated tools. There is deliberately no `app/loading.tsx`: a root loading boundary makes missing pages return HTTP 200 instead of 404, so loading screens live in per-section `loading.tsx` files.

## Photos (development only)

Photos in `public/images` are temporary open-licence images from Openverse (credits in `public/images/CREDITS.md`). `scripts/download-images.mjs` fetches them and `scripts/curate-images.mjs` removes the ones judged wrong and writes `mock/photo-manifest.json`. A product without a photo shows a grey box with its name. Before production, delete `public/images` (except what you keep), clear `mock/photo-manifest.json` to `[]`, and add real photos.

## Online payments

The checkout offers bKash and Nagad only when `GET /site-info` lists them (the backend's switch, off by default);
`/order/payment/[number]` is a 404 otherwise. See `backend/docs/payments.md`.

## The data layer

Components call only the functions in `src/lib/api/`. With an API, a failed call shows an empty state and never demo data. The assistant's replies are scripted (`askAssistant`).
