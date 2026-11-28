# Freya Trading storefront (frontend)

Customer-facing storefront for Freya Trading (public address: the SITE_URL setting). Next.js 15 (App Router), TypeScript, Tailwind CSS v4, Zustand, react-hook-form + zod, Phosphor icons, Plus Jakarta Sans. **Frontend only**: all data comes from a typed mock layer, so a real backend can replace it later.

## Run it

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
```

Other commands (all from `frontend/`): `npm run build`, `npm test` (Vitest), `npm run lint`, `npm run typecheck`.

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
| `mock/` | Mock data: categories, sellers, banners, products, districts, reviews, orders, landing pages |
| `public/images`, `public/brand` | Temporary photos and the logo/favicon |

## Editing things

- **Copy:** `messages/en.json` (UI), `content/pages.ts` (static pages), `mock/content.ts` (reviews, landing pages).
- **Company contacts** (hotline, emails, DBID, address): the backend's `COMPANY_*` settings, read from `GET /site-info`; page texts hold `{COMPANY_...}` tokens (`src/lib/company.ts`). Without an API those lines are hidden.
- **Other placeholders**: `src/config/site.ts`. `FREE_DELIVERY_THRESHOLD` is `null` until the client confirms the amount.
- **Products, sellers, categories:** `mock/products.ts`, `mock/sellers.json`, `mock/categories.json`.
- **Prices:** always render with `<Money amount={...} />` so the ৳ uses the right font.
- **Landing pages:** add an entry to `landingPages` in `mock/content.ts`.

## Motion

Only `transform` and `opacity` are animated, and `prefers-reduced-motion` turns movement off. Page transitions use the View Transitions API through `next-view-transitions` (rules in `src/app/globals.css`, page types in `src/components/ui/nav-markers.tsx`). The first-visit truck loader (`components/loading/SplashLoader.tsx`, plain CSS) is skipped for bots and automated tools. There is deliberately no `app/loading.tsx`: a root loading boundary makes missing pages return HTTP 200 instead of 404, so loading screens live in per-section `loading.tsx` files.

## Photos (development only)

Photos in `public/images` are temporary open-licence images from Openverse (credits in `public/images/CREDITS.md`). `scripts/download-images.mjs` fetches them and `scripts/curate-images.mjs` removes the ones judged wrong and writes `mock/photo-manifest.json`. A product without a photo shows a grey box with its name. Before production, delete `public/images` (except what you keep), clear `mock/photo-manifest.json` to `[]`, and add real photos.

## Swapping the mock layer for the backend (Phase 3)

Every function in `src/lib/api/index.ts` keeps its signature and returns a Promise. Replace each body with an HTTP call. Look for `TODO(Phase 3)` and `TODO(Phase 2)` (real sign-in replaces `MOCK_USER`). `placeOrder` currently stores orders in localStorage; the Freya AI replies come from the scripted `askAssistant`.
