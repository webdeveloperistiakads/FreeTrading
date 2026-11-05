# Project Overview — Freya Trading Marketplace

> **Read this file first.** It is the single source of truth for *what* we are building and *why*.
> Every other file in `/docs` explains *how*. If another doc conflicts with this one, this one wins
> until it is updated.

| Item | Value |
| --- | --- |
| Project name | Freya Trading Marketplace |
| Type | Multi-vendor e-commerce marketplace (B2C) |
| Market | Bangladesh |
| Currency | BDT (৳), no decimals shown to customers |
| Languages | English (default) + Bangla (বাংলা) |
| Reference product | Evaly (evaly.com.bd) — module set and UX patterns |
| Frontend | Next.js 15 (App Router, TypeScript, Tailwind CSS, Framer Motion) |
| Backend | Laravel 12 (REST API, Sanctum auth) |
| Database | MySQL 8 |
| Hosting | cPanel shared hosting (see `server.md` for limits) |
| Payment at launch | Cash on Delivery (COD) only |
| Couriers | Manual entry + Steadfast, Pathao, RedX integrations |
| Seller revenue model | Monthly subscription + per-sale commission (both admin-configurable) |
| Status | Frontend homepage built on mock data; backend not started |
| Last updated | 2026-11-04 |

---

## 1. What we are building

A marketplace where **many independent sellers** open stores and list products, and **customers**
buy from any store in one cart and pay **cash when the parcel arrives**. The platform (Freya Trading)
earns from seller **subscriptions** and a **commission** on each delivered sale.

There are four apps sharing one backend:

| App | Who uses it | Route / domain |
| --- | --- | --- |
| Storefront | Customers (guests and logged-in) | `/` |
| Customer account | Logged-in customers | `/account` |
| Seller Center | Approved sellers and their staff | `/seller` |
| Admin Panel | Platform staff | `/admin` |

All four are built in the same Next.js project and talk to one Laravel API.

---

## 2. Goals

1. **Trust first.** Every page repeats three promises: Cash on Delivery, Verified sellers, 7-day returns.
2. **Fast on cheap phones and slow networks.** Most users are on Android over mobile data.
3. **Easy for sellers.** A small shop owner can list a product in under 3 minutes from a phone.
4. **Admin controls everything without code**: banners, campaigns, fees, delivery zones, categories.
5. **Clean data.** No duplicate categories, brands or empty stores (Evaly's biggest weakness).

## 3. Non-goals (for Phase 1)

- Online payments (bKash, Nagad, cards) — planned for Phase 2, but the code must be ready for them.
- Native mobile apps — the website must be a good PWA instead.
- International shipping, multi-currency.
- Live chat between buyer and seller (use a WhatsApp/phone button for now).
- Auctions, pre-orders, group buying.

---

## 4. User roles

| Role | Can do |
| --- | --- |
| Guest | Browse, search, add to cart, track order by ID |
| Customer | Everything a guest can + checkout, orders, returns, reviews, wishlist, points |
| Seller (owner) | Manage own store, products, orders, payouts, subscription, staff |
| Seller staff | Limited Seller Center access set by the owner (e.g. orders only) |
| Admin (super) | Everything, including settings, fees and other admins |
| Admin (manager) | Catalogue, sellers, orders, returns, campaigns — no system settings |
| Support agent | Orders, returns, customers, tickets — read-only on money |

Full permission matrix: `backend.md` → Authorization.

---

## 5. Core modules (Phase 1 scope)

### Storefront
- Header with delivery-location chip, language toggle (EN / বাংলা), search with category scope, cart, wishlist
- Homepage built from admin-managed sections (hero, banners, flash sale, best sellers, new arrivals, featured stores, brands, FAQ)
- Category pages with subcategories, filters and sorting
- Search results with the same filters
- Product page: gallery, variants, price/discount, stock, store and brand line, Add to Cart, Buy Now, tabs (Description, Specifications, Q&A, Reviews), related products
- Store pages and store directory
- Brand pages
- Flash sale campaign page with countdown and stock cap
- Static pages: About, Help/FAQ, Terms, Privacy, Refund, Shipping, Blog

### Customer
- Phone + OTP login (password optional), profile, address book
- Cart (multi-seller), Buy Now, COD checkout with zone-based delivery fee
- Orders with status timeline, cancellation (before shipping), courier tracking
- Public order tracking by order ID + phone
- Returns with photos
- Reviews with photos, product Q&A
- Wishlist, notifications, Freya Points wallet

### Seller Center
- Registration → document upload → admin approval
- Store profile (logo, banner, about, policies)
- Products: create/edit, variants, images, stock, bulk upload (CSV)
- Orders: confirm, pack, hand to courier, print invoice/label
- Returns handling
- Payouts and statement
- Subscription plan and billing
- Basic analytics (sales, orders, top products)
- Staff accounts

### Admin Panel
- Dashboard (GMV, orders, new sellers, pending approvals)
- Sellers: approval, verification tier (Official / Verified), suspension
- Catalogue: categories (tree), brands, attributes, product moderation
- Orders and parcels: status override, courier assignment, COD reconciliation
- Returns and refunds
- Campaigns: flash sales, featured slots
- CMS: homepage sections, banners, pages, FAQ, blog
- Settings: delivery zones and fees, commission rules, subscription plans, points rules, SMS/email templates
- Reports: sales, commission, payouts, COD collection
- Audit log

Detailed screen lists: `frontend.md`. Detailed endpoints: `api.md`. Tables: `db.md`.

---

## 6. Key business rules (summary)

Full rules with edge cases live in `business-rules.md`.

| Rule | Value at launch |
| --- | --- |
| Payment | COD only; customer may inspect parcel before paying |
| Order split | One customer order → one **parcel per seller** |
| Delivery fee | Per parcel, by zone: Inside Dhaka / Dhaka suburbs / Outside Dhaka (admin sets amounts) |
| Delivery time shown | By zone (e.g. Dhaka 1–2 days, outside 3–5 days), admin-editable |
| Cancellation | Customer can cancel until the seller marks the parcel "Packed" |
| Failed delivery | 2 attempts, then parcel returns to seller and stock is restored |
| Return window | 7 days from delivery (category-level exceptions allowed) |
| Non-returnable | Opened hygiene items, perishables, digital goods, made-to-order |
| COD refunds | Credited as Freya Points, or bank/bKash transfer on request |
| Freya Points | Earned on delivered orders; redeemable at checkout; rate set by admin |
| Commission | % per category (with seller-level override), charged on delivered item value |
| Subscription | Monthly plan; unpaid after grace period → store hidden, Seller Center read-only |
| Seller payout | Weekly cycle; delivered + return-window-closed orders only; minus commission and fees |

---

## 7. Phases

| Phase | Scope | Exit criteria |
| --- | --- | --- |
| 0. Docs & design | This `/docs` folder, design tokens, wireframes | All docs approved |
| 1. MVP | Everything in section 5, COD only, manual + 3 courier APIs | First 20 sellers live, 100 real orders delivered |
| 2. Payments | bKash, Nagad, SSLCommerz; refunds to original method | Online share of orders > 20% |
| 3. Growth | Vouchers/coupons, store follow, seller ads, referral, push notifications | — |
| 4. Scale | Move off shared hosting to VPS, Redis, search engine (Meilisearch) | — |

---

## 8. Success metrics

| Metric | Target (first 6 months) |
| --- | --- |
| Largest Contentful Paint (mobile, 4G) | < 2.5 s |
| Checkout completion rate | > 60% of carts that reach checkout |
| Order delivery success (not returned/failed) | > 85% |
| Seller time to first product | < 10 minutes after approval |
| Customer return rate | < 5% |

---

## 9. Known risks

| Risk | Mitigation |
| --- | --- |
| cPanel shared hosting may not run the Next.js server well | Confirm Node.js App support before building; fallback plan in `server.md` |
| COD fake orders | Phone OTP at checkout, order limits per phone, blocklist |
| "Evaly" brand trust baggage in the market | Strong trust UI, transparent policies, no prepaid schemes |
| Duplicate / messy catalogue | Slug uniqueness, duplicate checks, admin approval for new brands/categories |
| Seller abandons orders | Auto-cancel unconfirmed orders after 48 h, seller performance score |

---

## 10. Documentation index

| File | Purpose |
| --- | --- |
| `project.md` | This file — what and why |
| `folder-structure.md` | Folder and file layout for frontend and backend |
| `frontend.md` | Next.js architecture, pages, components, state, performance |
| `backend.md` | Laravel architecture, services, jobs, auth, permissions |
| `api.md` | Every endpoint, request/response format, errors |
| `db.md` | Tables, columns, relations, indexes, migrations rules |
| `server.md` | cPanel setup, deployment, environment, backups |
| `lang.md` | English/Bangla translation rules and workflow |
| `ui.md` | Design system: colors (light/dark), type, spacing, components, motion |
| `rules.md` | Coding rules every developer and AI assistant must follow |
| `business-rules.md` | Detailed marketplace rules (orders, fees, returns, payouts) |
| `security.md` | Auth, OTP, rate limits, uploads, data protection |
| `seo.md` | Meta, URLs, sitemap, structured data |
| `git-workflow.md` | Branches, commits, PRs, releases |
| `decisions.md` | Log of major decisions and why they were made |

## 11. How to use these docs (for humans and AI assistants)

1. Read `project.md` and `rules.md` before writing any code.
2. Before working on a feature, read the docs for the layer you are touching.
3. If you change a rule, schema or endpoint, update the matching doc **in the same commit**.
4. If something is unclear, add it to the "Open questions" list below instead of guessing.

## 12. Open questions

- [ ] Brand colors and logo for Freya Trading (placeholders in `ui.md` until then)
- [ ] Exact subscription plan prices and commission % per category
- [ ] Delivery fee amounts per zone
- [ ] Freya Points earn/redeem rate
- [ ] Does the cPanel host support "Setup Node.js App" with Node 20+?
- [ ] Domain name and business contact details