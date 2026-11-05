# Frontend

> How the Next.js app is built: libraries, rendering, data, state, pages, performance.
> Folder locations are in `folder-structure.md`. Visual rules are in `ui.md`. Text rules are in `lang.md`.

---

## 1. Stack

| Concern | Choice | Notes |
| --- | --- | --- |
| Framework | **Next.js 15** (App Router) | `output: 'standalone'` for cPanel Node app (see `server.md`) |
| UI library | React 19 | Server Components by default |
| Language | TypeScript, `strict: true` | No `any`; use `unknown` + narrowing |
| Styling | Tailwind CSS + CSS variables | Tokens from `ui.md`; no inline hex values |
| Theme | `next-themes` | `light`, `dark`, `system`; class strategy on `<html>` |
| Animation | Framer Motion | Rules in `ui.md` → Motion |
| i18n | `next-intl` | `en` default (no prefix), `bn` under `/bn` |
| Server data (client side) | TanStack Query v5 | Cache, retries, optimistic updates |
| Client state | Zustand | Only for cart drawer, UI toggles, guest cart |
| Forms | React Hook Form + Zod | One Zod schema shared by form and API call |
| Icons | `lucide-react` | Import icons one by one |
| Carousels | Embla Carousel | Lightweight, touch-friendly |
| Toasts | `sonner` | One `<Toaster>` in root layout |
| Tables (admin) | TanStack Table | Server-side pagination/sort/filter |
| Charts (admin/seller) | Recharts | Lazy-loaded |
| Rich text (admin) | Tiptap | Product descriptions, CMS pages, blog |
| Dates | `date-fns` + `bn` locale | Asia/Dhaka timezone for display |
| Testing | Vitest + Testing Library; Playwright for E2E | See section 13 |
| Lint/format | ESLint (next config) + Prettier | Runs on commit |

Do not add a new dependency without a line in `decisions.md` explaining why an existing one won't do.

---

## 2. Rendering strategy

Default to **Server Components**. Add `'use client'` only to the smallest component that needs
interactivity (a button, a form, a carousel) — never to a whole page.

| Page | Rendering | Revalidation |
| --- | --- | --- |
| Homepage | Static + ISR | `revalidate: 300` and on-demand when admin edits CMS |
| Category, brand, store pages | ISR | `revalidate: 300` + on-demand tag `category:{id}` etc. |
| Product page | ISR | `revalidate: 120` + on-demand tag `product:{id}` on edit/stock change |
| Price, stock, delivery ETA on product page | Client fetch on mount | Always fresh (never trust ISR for stock) |
| Search results | Dynamic (SSR) | No cache, `searchParams` driven |
| Campaign / flash sale | ISR `revalidate: 60` | Countdown runs client-side from server `ends_at` |
| Cart, checkout | Client-rendered inside a server shell | No cache |
| Account, Seller Center, Admin | Dynamic, auth-protected | `cache: 'no-store'` |
| CMS pages, blog | Static + ISR | On-demand on publish |

On-demand revalidation: Laravel calls `POST /api/revalidate` (Next route handler) with a secret and a
list of tags after any admin/seller change that affects public pages.

**If the cPanel host cannot run Node.js**, see `server.md` → Fallback; that mode loses ISR/SSR and
must be treated as temporary.

---

## 3. Data fetching

### 3.1 One API client

All calls go through `lib/api-client.ts`. Never call `fetch` with a raw URL in a component.

The client:
- prefixes `NEXT_PUBLIC_API_URL` + `/api/v1`
- sends `Accept: application/json`, `Accept-Language: en|bn`
- forwards auth cookies on the server (from `cookies()`), uses `credentials: 'include'` in the browser
- parses the standard error envelope from `api.md` and throws a typed `ApiError`
- sets Next cache options per call (`next: { revalidate, tags }`)

### 3.2 Where data is fetched

| Situation | How |
| --- | --- |
| Public page content | Server Component `await api.get(...)` with ISR tags |
| Data that changes per user or per second | TanStack Query in a client component |
| Mutations (add to cart, place order) | TanStack Query `useMutation` → invalidate related queries |
| Forms in Seller/Admin | React Hook Form → mutation → toast → invalidate list |

Query keys follow `[domain, scope, params]`, e.g. `['cart']`, `['orders','list',{page:1}]`,
`['product','stock',productId]`. Define them in `features/<x>/keys.ts`.

### 3.3 Loading and error states

- Every route segment that fetches data has a `loading.tsx` with **skeletons shaped like the real content**
  (never a full-page spinner).
- Every route segment has an `error.tsx` with a retry button and a friendly translated message.
- Empty lists use the shared `<EmptyState>` with an illustration, a message and one action.

---

## 4. Authentication on the frontend

- **Laravel Sanctum, cookie-based SPA auth.** Frontend `example.com`, API `api.example.com`
  (same root domain so cookies work). Details in `security.md`.
- Login flow: phone → OTP → session cookie set by Laravel. Password login is optional for sellers/admins.
- `middleware.ts` protects `/account/*`, `/seller/*` (except `/seller/register`), `/admin/*`:
  if no session cookie → redirect to `/login?next=<path>`.
- The real role check happens on the server layout of each area (`/seller/layout.tsx` calls `/auth/me`
  and redirects if the role is wrong). Middleware only checks that a session exists.
- Never store tokens in `localStorage`.

---

## 5. State

| State | Lives in |
| --- | --- |
| Anything from the API | TanStack Query cache (or server props) |
| Guest cart | Zustand persisted to `localStorage` (`freya-cart-v1`) |
| Logged-in cart | Server (`/cart` endpoints); guest cart merges on login, then local copy is cleared |
| Delivery location (zone) | Cookie `freya_zone` so the server can render correct fees/ETAs |
| Theme | `next-themes` (localStorage + class) |
| Locale | URL (`/bn/...`) + cookie `NEXT_LOCALE` |
| Filters, sort, page on listings | **URL search params** (shareable, back button works) |
| Modal/drawer open, mobile menu | Local `useState` or a tiny Zustand store |

Do not put API data into Zustand.

---

## 6. Page inventory

### 6.1 Storefront

| Route | Purpose | Key components |
| --- | --- | --- |
| `/` | Homepage built from CMS sections | `HomeSectionRenderer`, `HeroBanner`, `FlashSale`, `ProductRail`, `TabbedProductRail`, `StoreRail`, `BrandRail`, `TrustStrip`, `FaqAccordion` |
| `/category/[slug]` | Department / leaf category | `Breadcrumb`, `SubcategoryTiles`, `FilterSidebar`, `SortSelect`, `ProductGrid`, `LoadMore` |
| `/search?q=` | Search results | Same as category + `DidYouMean`, `NoResults` |
| `/product/[slug]` | Product detail | `ProductGallery`, `PriceBlock`, `VariantPicker`, `QtyStepper`, `AddToCartBar` (sticky on mobile), `ServiceTiles`, `ProductTabs`, `StoreMiniCard`, `RelatedProducts` |
| `/store/[slug]` | Seller storefront | `StoreHeader` (banner, logo, tier badge, rating, stats), tabs Products / About / Reviews |
| `/stores` | Store directory | `StoreCard` grid, search, pagination |
| `/brand/[slug]` | Brand page | Brand header + listing |
| `/campaign/[slug]` | Flash sale / campaign | `CampaignHero`, `Countdown`, `ProductGrid` with stock-cap bars |
| `/cart` | Cart grouped by seller | `CartParcelGroup`, `CartItem`, `CartSummary` |
| `/checkout` | COD checkout | `AddressStep`, `ParcelReview`, `OrderSummary`, `PlaceOrderButton` |
| `/checkout/success/[number]` | Confirmation | Order number, parcels, what happens next |
| `/track` | Track by order number + phone | `TrackForm`, `StatusTimeline` |
| `/page/[slug]` | About, Terms, Privacy, Refund, Shipping, Help | `CmsContent` |
| `/blog`, `/blog/[slug]` | Blog | `PostCard`, `PostContent` |

### 6.2 Customer account

`/account` (overview) · `/orders` · `/orders/[number]` (timeline, parcels, cancel, request return, invoice) ·
`/returns` · `/addresses` · `/wishlist` · `/points` (balance + ledger) · `/reviews` (to-review + written) ·
`/notifications` · `/profile` (name, email, phone change with OTP, delete account).

Mobile: account home is a list of large tappable rows; desktop: left sidebar + content.

### 6.3 Seller Center

Dashboard (today's orders, pending actions, sales chart) · Products (list, create/edit wizard, bulk CSV,
stock quick-edit) · Orders (tabs by status, bulk confirm, print labels) · Returns · Payouts (statements,
upcoming payout) · Subscription (plan, invoices, renew) · Store settings (profile, banner, policies,
pickup address) · Staff (invite, permissions) · Reviews & Q&A (reply) · Notifications.

Onboarding `/seller/register`: account → business info → documents → pickup address → plan → submitted
(status page until approved).

### 6.4 Admin Panel

Dashboard · Sellers (applications, list, detail, tier, suspend) · Products (moderation queue, list) ·
Categories (drag-and-drop tree) · Brands · Attributes · Orders & parcels · Returns · Customers ·
Campaigns · CMS (homepage builder, banners, pages, FAQ, blog, menus) · Reviews moderation ·
Reports · Settings (zones/fees, commission rules, plans, points, SMS/email templates, site info) ·
Admins & roles · Audit log.

Admin uses dense tables, keyboard-friendly forms, and is desktop-first (but must not break on tablet).

---

## 7. Shared component contracts

These components are used everywhere; changing their props is a breaking change.

### `ProductCard`
Props: `product: ProductSummary`, `variant?: 'default' | 'flash' | 'compact'`, `priority?: boolean`.
Shows: image (lazy unless `priority`), discount badge, store name + tier badge, title (2 lines max),
price + struck compare price, rating or "New", sold count, and either a stock-cap bar (`flash`) or a
delivery line. Whole card is one link; "Add to cart" and wishlist heart are separate buttons inside.

### `PriceTag`
Props: `price`, `comparePrice?`, `size`. Formats with `lib/format.money()` (locale-aware digits, ৳ prefix,
no decimals). Never format money anywhere else.

### `FilterSidebar`
Reads and writes URL params only. Filters: price range (slider + inputs), brand, seller tier, rating,
discount, in-stock, attributes from the API's `facets`. Mobile: opens as a bottom sheet with
"Show N results".

### `Countdown`
Props: `endsAt` (ISO, from server). Computes from server time offset (`/time` header) so a wrong phone
clock cannot show a false timer. Hides itself and triggers `router.refresh()` at zero. Also takes `locale` and
`labels` as props so the translation runtime stays out of first-load JS. Until a `/time` source is agreed, the
offset comes from the `Date` header of a same-origin `HEAD` request (`api.serverClockOffsetMs`).

---

## 8. Forms

- Every form: React Hook Form + `zodResolver(schema)`.
- Show field errors under the field, translated. Map API `422` errors back to fields with `setError`.
- Disable submit while pending; show a spinner inside the button, keep its width.
- Phone input: Bangladeshi format only, normalise to `01XXXXXXXXX` (11 digits) before sending.
- Bangla digits typed by users (০-৯) are converted to ASCII before validation.
- Seller product form is a multi-step wizard with autosave to a draft every 10 seconds.

---

## 9. Images

- Use `next/image` for everything. Provide `sizes` on every responsive image.
- Homepage release: `images.unoptimized = true` for the SVG placeholders; see `decisions.md` #19.
  Restore optimisation with a Linux build before introducing raster catalogue images.
- Product images come from the API as WebP with `sm` (300px), `md` (600px), `lg` (1200px) variants;
  use the closest variant as `src` and let Next resize the rest.
- Only the first above-the-fold image per page gets `priority`.
- Every image has `alt` (product title for products; empty `alt=""` for decorative images).
- Placeholder: `placeholder="blur"` with the API's tiny `blur_data` string.

---

## 10. Performance budgets

| Metric (mobile, mid-range Android, 4G) | Budget |
| --- | --- |
| LCP | < 2.5 s |
| INP | < 200 ms |
| CLS | < 0.1 |
| JS on first load (homepage, gzipped) | < 170 KB |
| Product page HTML | < 100 KB |

How we stay within budget:
- Server Components by default; client components are leaves.
- `next/dynamic` for heavy client pieces: charts, rich text editor, image zoom, review photo viewer.
- Fonts self-hosted with `next/font/local`, `display: swap`, only the weights used (see `ui.md`).
- No full-library imports (`import { x } from 'lodash'` is banned; write the helper).
- Lists over 50 items in admin/seller use virtualisation.
- Third-party scripts (Pixel, GTM, analytics) load with `next/script strategy="afterInteractive"`
  or `lazyOnload`, and only after cookie consent where required.

---

## 11. Tracking and analytics

- Google Tag Manager container loads all marketing tags; no tag is hard-coded except GTM.
- A typed `track(event, payload)` helper in `lib/analytics.ts` pushes to `dataLayer`.
- Standard e-commerce events: `view_item_list`, `view_item`, `add_to_cart`, `remove_from_cart`,
  `begin_checkout`, `add_shipping_info`, `purchase` (fired on the success page, once per order — guard
  with a sessionStorage flag).
- Meta Pixel + Conversions API: browser event ID must equal the server event ID sent by Laravel for
  deduplication.

---

## 12. Accessibility

- All interactive elements reachable and usable by keyboard; visible focus ring from `ui.md`.
- Buttons are `<button>`, links are `<a>`; never a clickable `<div>`.
- Icon-only buttons have an `aria-label` (translated).
- Color contrast AA in both themes (checked in `ui.md`).
- Modals and sheets trap focus and close on `Esc`.
- Respect `prefers-reduced-motion` (Framer Motion `useReducedMotion`).
- Touch targets at least 44×44 px.

---

## 13. Testing

| Level | Tool | What |
| --- | --- | --- |
| Unit | Vitest | `lib/format`, cart math, Zod schemas, hooks |
| Component | Testing Library | ProductCard, PriceTag, FilterSidebar, forms |
| E2E | Playwright | Browse → add to cart → checkout (COD) → order visible in account; seller confirms order; admin approves seller |

E2E runs against a seeded local backend. Critical flows must pass before every release.

For the homepage-only mock release, `npm run test:behaviour` runs the recovered 53-check browser suite.
`npm run test:homepage-review` captures `/` and `/bn` at 360, 768, 1024 and 1440 px in both themes,
checks exact Bengali font downloads and screen-reader names, checks page overflow and browser errors,
and runs axe WCAG A/AA audits. Screenshots and `review.json` are in `doc/assets/homepage-release/`.
Set `BASE_URL` to the running production build (default `http://127.0.0.1:3000`).
The behaviour suite expects `REVALIDATE_SECRET=test-secret` on the local test server and test process;
this value is only a test fixture and must not be configured on the live host.

Browser tooling is reused from an existing external install; application dependencies are unchanged.
Set `FREYA_BROWSER_TOOLS` to a directory containing a package.json whose node_modules includes
`playwright-core` and `axe-core`; Chrome must be installed. Without this override the scripts resolve
those tools from the frontend. No new package is installed automatically.

---

## 14. PWA

- `manifest.webmanifest` with name, icons, theme colors for both themes.
- Service worker caches static assets and the offline page only — never API responses with prices.
- "Add to home screen" prompt shown after the second visit, dismissible.

---

## 15. Checklist for a new page

- [ ] Route in the right group with `page.tsx`, `loading.tsx`, `error.tsx`
- [ ] `generateMetadata` using `lib/seo.ts` (see `seo.md`)
- [ ] All strings in `en` and `bn` message files
- [ ] Works in light and dark theme
- [ ] Works at 360 px wide and at 1440 px
- [ ] Keyboard and screen-reader check
- [ ] Data fetched with the correct cache/revalidate setting from section 2
- [ ] Analytics event added if it is part of the funnel