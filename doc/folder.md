# Folder Structure

> Where every file lives, and why. If you create a file in a place not described here, either move it
> or update this doc in the same commit.

---

## 1. Repository layout (monorepo)

One Git repository, three top-level folders. Frontend and backend are deployed separately but
versioned together so an API change and the UI that uses it ship in one commit.

```
freya-marketplace/
├── frontend/            # Next.js 15 app (storefront, account, seller center, admin)
├── backend/             # Laravel 12 REST API
├── docs/                # This documentation
├── .github/             # PR template, issue templates, CI workflows (optional)
├── .editorconfig        # Shared indentation / line-ending rules
├── .gitignore
└── README.md            # Short: what this is + "read /docs/project.md first"
```

### `/docs`

```
docs/
├── project.md
├── folder-structure.md
├── frontend.md
├── backend.md
├── api.md
├── db.md
├── server.md
├── lang.md
├── ui.md
├── rules.md
├── business-rules.md
├── security.md
├── seo.md
├── git-workflow.md
├── decisions.md
└── assets/              # Diagrams, wireframes, screenshots referenced by docs
```

---

## 2. Frontend — `frontend/`

```
frontend/
├── public/
│   ├── icons/                    # PWA icons, favicon set
│   ├── images/                   # Static images (placeholders, empty states, payment logos)
│   ├── fonts/                    # Self-hosted font files (see ui.md)
│   └── manifest.webmanifest
│
├── src/
│   ├── app/                      # Next.js App Router — routes ONLY (thin files)
│   │   ├── [locale]/             # "en" (default, no prefix) or "bn" — see lang.md
│   │   │   ├── (storefront)/     # Route group: public shop, shares StoreLayout
│   │   │   │   ├── page.tsx                      # Homepage
│   │   │   │   ├── category/[slug]/page.tsx
│   │   │   │   ├── product/[slug]/page.tsx
│   │   │   │   ├── store/[slug]/page.tsx
│   │   │   │   ├── stores/page.tsx
│   │   │   │   ├── brand/[slug]/page.tsx
│   │   │   │   ├── search/page.tsx
│   │   │   │   ├── campaign/[slug]/page.tsx      # Flash sale / campaign pages
│   │   │   │   ├── cart/page.tsx
│   │   │   │   ├── checkout/page.tsx
│   │   │   │   ├── track/page.tsx
│   │   │   │   ├── blog/…
│   │   │   │   ├── page/[slug]/page.tsx          # CMS pages: about, terms, privacy…
│   │   │   │   └── layout.tsx
│   │   │   │
│   │   │   ├── (auth)/           # Login, OTP, register — minimal layout
│   │   │   │   ├── login/page.tsx
│   │   │   │   └── layout.tsx
│   │   │   │
│   │   │   ├── account/          # Customer area (protected)
│   │   │   │   ├── page.tsx                      # Overview
│   │   │   │   ├── orders/page.tsx
│   │   │   │   ├── orders/[number]/page.tsx
│   │   │   │   ├── returns/…
│   │   │   │   ├── addresses/page.tsx
│   │   │   │   ├── wishlist/page.tsx
│   │   │   │   ├── points/page.tsx
│   │   │   │   ├── reviews/page.tsx
│   │   │   │   ├── notifications/page.tsx
│   │   │   │   ├── profile/page.tsx
│   │   │   │   └── layout.tsx
│   │   │   │
│   │   │   ├── seller/           # Seller Center (protected, role: seller)
│   │   │   │   ├── register/…                    # Public seller onboarding
│   │   │   │   ├── page.tsx                      # Dashboard
│   │   │   │   ├── products/…
│   │   │   │   ├── orders/…
│   │   │   │   ├── returns/…
│   │   │   │   ├── payouts/…
│   │   │   │   ├── subscription/…
│   │   │   │   ├── store-settings/…
│   │   │   │   ├── staff/…
│   │   │   │   └── layout.tsx
│   │   │   │
│   │   │   ├── [...rest]/page.tsx # Calls notFound() for unbuilt routes; must stay outside (storefront)
│   │   │   ├── layout.tsx         # Locale layout: <html lang>, fonts, providers
│   │   │   └── not-found.tsx
│   │   │
│   │   ├── admin/                 # Admin Panel — English only, no [locale]
│   │   │   ├── page.tsx
│   │   │   ├── sellers/…
│   │   │   ├── products/…
│   │   │   ├── categories/…
│   │   │   ├── brands/…
│   │   │   ├── orders/…
│   │   │   ├── returns/…
│   │   │   ├── campaigns/…
│   │   │   ├── cms/…                             # Homepage sections, banners, pages, FAQ, blog
│   │   │   ├── customers/…
│   │   │   ├── reports/…
│   │   │   ├── settings/…
│   │   │   └── layout.tsx
│   │   │
│   │   ├── api/                   # Next.js route handlers — ONLY for revalidate webhooks, OG images
│   │   ├── sitemap.ts
│   │   ├── robots.ts
│   │   └── global-error.tsx
│   │
│   ├── components/
│   │   ├── ui/                    # Design-system primitives: Button, Input, Badge, Modal, Sheet…
│   │   ├── layout/                # Header, Footer, BottomNav, Sidebar, Breadcrumb
│   │   ├── product/               # ProductCard, ProductGallery, PriceTag, VariantPicker…
│   │   ├── listing/               # FilterSidebar, SortSelect, ProductGrid, Pagination
│   │   ├── cart/                  # CartItem, CartSummary, MiniCart
│   │   ├── checkout/              # AddressForm, ParcelSummary, PlaceOrderButton
│   │   ├── store/                 # StoreHeader, StoreCard
│   │   ├── home/                  # One component per homepage section type
│   │   ├── seller/                # Seller Center–only components
│   │   ├── admin/                 # Admin-only components (DataTable, StatCard…)
│   │   └── shared/                # Used everywhere but not a primitive: EmptyState, Countdown…
│   │
│   ├── features/                  # Feature logic that is bigger than one component
│   │   ├── auth/                  # hooks, forms, schemas for login/OTP
│   │   ├── cart/
│   │   ├── checkout/
│   │   ├── wishlist/
│   │   └── …
│   │       ├── api.ts             # Calls to the backend for this feature
│   │       ├── hooks.ts           # React Query hooks
│   │       ├── schema.ts          # Zod schemas
│   │       ├── store.ts           # Zustand store (only if client state is needed)
│   │       └── types.ts
│   │
│   ├── lib/
│   │   ├── api-client.ts          # Fetch wrapper: base URL, auth header, locale header, errors
│   │   ├── auth.ts                # Session helpers (server + client)
│   │   ├── format.ts              # money(), date(), number() — Bangla digits aware
│   │   ├── seo.ts                 # buildMetadata() helper
│   │   ├── constants.ts
│   │   └── utils.ts               # cn() and tiny helpers only
│   │
│   ├── i18n/
│   │   ├── config.ts              # Locales, default locale
│   │   ├── request.ts             # next-intl request config
│   │   └── messages/
│   │       ├── en/                # One JSON per namespace: common.json, product.json, checkout.json…
│   │       └── bn/                # Same files, same keys
│   │
│   ├── styles/
│   │   ├── globals.css            # Tailwind layers + CSS variables (tokens) for light/dark
│   │   └── tokens.css             # Generated/maintained from ui.md
│   │
│   ├── types/                     # Shared TS types that mirror API resources (Product, Order…)
│   ├── hooks/                     # Generic hooks: useMediaQuery, useDebounce, useCountdown
│   ├── providers/                 # QueryProvider, ThemeProvider, IntlProvider
│   ├── mocks/                     # Typed API fixtures, used when NEXT_PUBLIC_USE_MOCKS=true
│   └── middleware.ts              # Locale detection + route protection
│
├── scripts/                      # i18n-check, package-release
├── .env.example
├── next.config.ts
├── tailwind.config.ts
├── tsconfig.json
├── eslint.config.mjs
├── prettier.config.mjs
└── package.json
```

### Frontend placement rules

| You are adding… | Put it in… |
| --- | --- |
| A new URL | `src/app/…/page.tsx` — keep it thin: fetch data, render a component |
| A reusable visual element with no business logic | `components/ui/` |
| A component used by one domain (product, cart…) | `components/<domain>/` |
| Data fetching, mutations, form schemas | `features/<feature>/` |
| A helper used in 3+ places | `lib/` |
| Text the user sees | `i18n/messages/en/*.json` **and** `bn/*.json` — never hard-coded |
| A color, radius, shadow, font size | `styles/tokens.css` via `ui.md` — never a raw hex in a component |

- File names: `kebab-case.tsx` for files, `PascalCase` for component names inside.
- One component per file. Co-locate a component's test as `name.test.tsx` next to it.
- No `index.ts` barrel files inside `components/` (they slow builds and hide imports).

---

## 3. Backend — `backend/`

```
backend/
├── app/
│   ├── Actions/                   # Single-purpose business operations (one public handle())
│   │   ├── Order/                 # PlaceOrder, CancelOrder, SplitIntoParcels…
│   │   ├── Seller/                # ApproveSeller, SuspendSeller…
│   │   ├── Payout/                # GenerateWeeklyPayouts…
│   │   └── …
│   │
│   ├── Services/                  # Reusable integrations and calculators
│   │   ├── Courier/
│   │   │   ├── CourierInterface.php
│   │   │   ├── SteadfastCourier.php
│   │   │   ├── PathaoCourier.php
│   │   │   ├── RedxCourier.php
│   │   │   ├── ManualCourier.php
│   │   │   └── CourierManager.php
│   │   ├── Payment/               # PaymentGatewayInterface + CodGateway (bKash etc. in Phase 2)
│   │   ├── Sms/                   # SmsInterface + provider driver
│   │   ├── Pricing/               # DeliveryFeeCalculator, CommissionCalculator
│   │   └── Points/                # PointsLedgerService
│   │
│   ├── Enums/                     # OrderStatus, ParcelStatus, ReturnStatus, SellerTier, Role…
│   ├── Events/                    # OrderPlaced, ParcelDelivered, ReturnApproved…
│   ├── Listeners/
│   ├── Jobs/                      # Queued work: SendSms, SyncCourierStatus, ProcessImage…
│   ├── Notifications/             # Email/SMS/database notifications
│   ├── Exceptions/                # Domain exceptions + Handler customisation
│   │
│   ├── Http/
│   │   ├── Controllers/
│   │   │   └── Api/
│   │   │       └── V1/
│   │   │           ├── Storefront/    # Public: products, categories, stores, search, cms
│   │   │           ├── Auth/          # OTP, login, logout, me
│   │   │           ├── Customer/      # Cart, checkout, orders, returns, addresses, wishlist…
│   │   │           ├── Seller/        # Seller Center endpoints
│   │   │           ├── Admin/         # Admin Panel endpoints
│   │   │           └── Webhooks/      # Courier status callbacks
│   │   ├── Requests/              # FormRequest validation, mirrors controller folders
│   │   ├── Resources/             # API Resources (JSON shape), mirrors controller folders
│   │   └── Middleware/            # SetLocale, EnsureSellerActive, EnsureRole…
│   │
│   ├── Models/                    # Eloquent models, one per table
│   ├── Policies/                  # Authorization per model
│   ├── Observers/                 # Model side-effects (slug generation, cache bust)
│   ├── Support/                   # Small helpers: Money, Phone (BD format), Slug
│   └── Providers/
│
├── bootstrap/
├── config/                        # Includes config/marketplace.php for platform defaults
├── database/
│   ├── migrations/
│   ├── factories/
│   └── seeders/                   # Roles, admin user, zones, demo catalogue (local only)
│
├── lang/
│   ├── en/                        # Validation + API messages
│   └── bn/
│
├── resources/views/               # Only email templates, invoice/label PDFs
├── routes/
│   ├── api.php                    # Loads the files below under /api/v1
│   ├── api/storefront.php
│   ├── api/auth.php
│   ├── api/customer.php
│   ├── api/seller.php
│   ├── api/admin.php
│   ├── api/webhooks.php
│   └── console.php                # Scheduled tasks
│
├── storage/
├── tests/
│   ├── Feature/                   # Mirrors Http/Controllers/Api/V1
│   └── Unit/                      # Actions, Services, calculators
├── .env.example
├── composer.json
└── phpunit.xml
```

### Backend placement rules

| You are adding… | Put it in… |
| --- | --- |
| An endpoint | Controller in the right `V1/<area>/` folder + route in `routes/api/<area>.php` |
| Input validation | A `FormRequest` — never `$request->validate()` in controllers |
| The JSON shape of a response | An API `Resource` — never return a model directly |
| Business logic that changes data | An `Action` (e.g. `PlaceOrder`) — controllers stay under ~20 lines |
| A third-party integration | `Services/<Name>/` behind an interface |
| A status or type list | A backed `Enum` in `Enums/` |
| Slow work (SMS, image resize, courier sync) | A queued `Job` |
| A setting admins can change | `settings` table (see `db.md`), not `.env` |

- Class names: `PascalCase`; Actions are verbs (`CancelOrder`), Services are nouns (`DeliveryFeeCalculator`).
- Seller and Admin controllers never share a class, even when logic looks similar — share the Action instead.

---

## 4. Uploaded files (storage layout)

All user uploads go to `backend/storage/app/public` (symlinked to `public/storage`), or to S3-compatible
storage later. Paths use IDs, never original file names.

```
storage/app/public/
├── products/{product_id}/{uuid}.webp       # + {uuid}_sm.webp, {uuid}_md.webp thumbnails
├── stores/{store_id}/logo.webp, banner.webp
├── brands/{brand_id}/logo.webp
├── categories/{category_id}/icon.webp
├── banners/{uuid}.webp
├── reviews/{review_id}/{uuid}.webp
├── returns/{return_id}/{uuid}.webp
└── private/                                # NOT public: seller documents (trade licence, NID)
    └── sellers/{seller_id}/{uuid}.{ext}
```

Seller verification documents are **never** in the public disk. See `security.md`.

---

## 5. Environment files

| File | Committed? | Purpose |
| --- | --- | --- |
| `frontend/.env.example` | Yes | Every variable the frontend needs, with dummy values |
| `frontend/.env.local` | No | Your local values |
| `backend/.env.example` | Yes | Every variable the backend needs, with dummy values |
| `backend/.env` | No | Real values on each machine/server |

The full variable list is in `server.md`.