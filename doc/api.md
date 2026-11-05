# API

> The contract between the Next.js frontend and the Laravel backend.
> If an endpoint is not in this file, it does not exist yet. Add it here in the same commit that adds it in code.

---

## 1. Basics

| Item | Value |
| --- | --- |
| Base URL | `https://api.<domain>/api/v1` (local: `http://localhost:8000/api/v1`) |
| Format | JSON only, UTF-8 |
| Versioning | URL prefix `/v1`. Breaking changes → `/v2`; additive changes stay in `v1` |
| Auth | Sanctum cookie session (see section 3) |
| Time | ISO 8601 with offset, server time zone `Asia/Dhaka`, e.g. `2026-11-04T16:05:00+06:00` |
| Money | Integers in **poisha** (`119000` = ৳1,190). Field names end in `_amount` or are `price`, `compare_price` |
| IDs | Numeric `id` internally; public URLs use `slug`; orders use `number` (e.g. `FT-261104-0042`) |
| Naming | `snake_case` keys, plural resource paths (`/products`), kebab-case multi-word paths (`/flash-sales`) |

### Request headers

| Header | Required | Purpose |
| --- | --- | --- |
| `Accept: application/json` | Always | Forces JSON errors |
| `Accept-Language: en` or `bn` | Always | Language of names, messages, validation errors |
| `X-XSRF-TOKEN` | On POST/PUT/PATCH/DELETE from browser | CSRF protection (Sanctum) |
| `X-Zone: dhaka_inside` | Storefront reads | Delivery fee/ETA shown on cards and product page |
| `Idempotency-Key: <uuid>` | `POST /checkout/place-order` | Stops double orders on double-tap or retry |

---

## 2. Response format

### Success — single item

```json
{
  "data": { "id": 12, "slug": "xiaomi-keyboard-mouse-a70f", "title": "…" },
  "meta": {}
}
```

### Success — list (paginated)

```json
{
  "data": [ { … }, { … } ],
  "meta": {
    "current_page": 1,
    "per_page": 24,
    "total": 45,
    "last_page": 2,
    "facets": { … }            // only on product listings
  },
  "links": { "next": "…?page=2", "prev": null }
}
```

### Error

```json
{
  "error": {
    "code": "validation_failed",
    "message": "The given data was invalid.",
    "fields": { "phone": ["Enter a valid Bangladeshi mobile number."] }
  }
}
```

`message` and `fields` are translated per `Accept-Language`. The frontend switches on `code`, never on `message`.

### Status codes and error codes

| HTTP | `code` | When |
| --- | --- | --- |
| 400 | `bad_request` | Malformed request |
| 401 | `unauthenticated` | No/expired session |
| 403 | `forbidden` | Logged in but not allowed (wrong role, wrong store) |
| 403 | `seller_inactive` | Seller store suspended or unpaid |
| 404 | `not_found` | Resource missing or hidden |
| 409 | `invalid_transition` | Status change not allowed from current state |
| 409 | `duplicate_request` | Same `Idempotency-Key` already processed (returns original order in `data`) |
| 422 | `validation_failed` | Field errors in `fields` |
| 422 | `cart_changed` | Price/stock changed since cart loaded; `data` has the fresh cart |
| 422 | `out_of_stock` | Item no longer available |
| 422 | `otp_invalid` / `otp_expired` | OTP problems |
| 429 | `too_many_requests` | Rate limit hit; `Retry-After` header set |
| 500 | `server_error` | Unexpected; message is generic, details only in logs |

---

## 3. Authentication flow

1. `GET /sanctum/csrf-cookie` (outside `/api/v1`) → sets `XSRF-TOKEN` cookie.
2. `POST /auth/otp/send` `{ phone, purpose: "login" }` → `200 { data: { expires_in: 120, resend_in: 60 } }`.
3. `POST /auth/otp/verify` `{ phone, code }` → session cookie set, returns the user.
   New phone numbers are registered automatically (name asked later).
4. `GET /auth/me` → current user with `roles`, `permissions`, and `store` (if seller).
5. `POST /auth/logout`.

Sellers/admins may also use `POST /auth/login` `{ phone_or_email, password }`; admins must have 2FA (OTP)
on top of the password (see `security.md`).

---

## 4. Listing conventions

| Param | Example | Meaning |
| --- | --- | --- |
| `page`, `per_page` | `page=2&per_page=24` | Pagination (max `per_page` = 60 public, 100 admin) |
| `sort` | `sort=price_asc` | One of: `relevance`, `best_selling`, `newest`, `price_asc`, `price_desc`, `rating`, `discount` |
| `q` | `q=kettle` | Search text |
| `price_min`, `price_max` | `price_min=100000` | In poisha |
| `brand[]` | `brand[]=xiaomi&brand[]=bajaj` | Brand slugs |
| `tier[]` | `tier[]=official` | Seller tier: `official`, `verified` |
| `rating_min` | `rating_min=4` | Minimum average rating |
| `discount_min` | `discount_min=20` | Minimum discount % |
| `in_stock` | `in_stock=1` | Only in-stock items |
| `attr[<code>][]` | `attr[color][]=black` | Attribute filters from facets |
| `filter[status]` | `filter[status]=pending` | Generic filter for account/seller/admin lists |

Product listings return `meta.facets` with counts so the filter sidebar can render:

```json
"facets": {
  "price_ranges": [ { "min": 0, "max": 100000, "count": 5 } ],
  "brands": [ { "slug": "bajaj", "name": "Bajaj", "count": 7 } ],
  "tiers": [ { "value": "verified", "count": 45 } ],
  "attributes": [ { "code": "capacity", "name": "Capacity", "values": [ { "value": "2L", "count": 4 } ] } ]
}
```

---

## 5. Core resource shapes

### ProductSummary (cards)

```json
{
  "id": 812,
  "slug": "xiaomi-wxjs01ym-keyboard-mouse-a70f",
  "title": "Xiaomi WXJS01YM Wireless Keyboard and Mouse Combo",
  "image": { "sm": "…_sm.webp", "md": "…_md.webp", "blur": "data:image/webp;base64,…" },
  "price": 119000,
  "compare_price": 500000,
  "discount_percent": 76,
  "rating": { "average": 5.0, "count": 2 },
  "sold_count": 51,
  "in_stock": true,
  "store": { "slug": "bolaimart", "name": "Bolaimart", "tier": "official" },
  "campaign": { "slug": "flash-nov", "stock_cap": 50, "sold": 18, "ends_at": "…" },   // null if none
  "delivery": { "fee_amount": 6000, "eta_text": "1–2 days" }                            // from X-Zone
}
```

### Homepage and shell resources

Added for the homepage build; this file listed these endpoints without their shapes. All text is already in
the request's locale.

```json
// GET /home → data: HomeSection[] in display order. Every section has:
{ "id": 3, "type": "flash_sale", "title": "Flash sale", "subtitle": null, "config": { } }

// Extra fields by type
// hero:         config { autoplay_ms }, banners[]
// banner_row:   banners[]
// flash_sale:   config { campaign_slug, ends_at }, products[] (ProductSummary)
// product_rail: config { layout: "rail"|"grid", source, per_page }, products[], pagination (list meta)
// tabbed_rail:  tabs[] { key, label, category_slug, products[] }
//               Only the first tab (category_slug null) carries products. The others load from
//               GET /categories/{category_slug}/products?sort=best_selling&per_page=8
// store_rail:   stores[] { slug, name, tier, logo, products_count }
// brand_rail:   brands[] { slug, name }
// faq:          faqs[] { id, question, answer }
// html:         config { block: "category_shortcuts"|"seller_cta"|"seo_text" },
//               categories[] { slug, name, icon } for category_shortcuts

// Banner
{ "id": 1, "image_path": "…", "image_mobile_path": "…", "link": "/category/kitchen", "alt": "…" }

// GET /menu → data: MenuNode[]
{ "slug": "kitchen", "name": "Kitchen", "children": [ { "slug": "kettles", "name": "Electric kettles" } ] }

// GET /zones → data: Zone[]
{ "code": "dhaka_inside", "name": "Inside Dhaka", "fee_amount": 6000, "eta_text": "1–2 days" }

// GET /settings/public → data
{ "site_name": "…", "hotline": "…", "support_email": "…",
  "social_links": { "facebook": null, "youtube": null }, "features": { "wishlist": true, "points": true } }
```

### ProductDetail

ProductSummary plus: `images[]`, `description_html`, `specifications[] {name, value}`,
`variants[] {id, sku, options {color, size}, price, compare_price, stock, image}`,
`options[] {code, name, values[]}`, `brand {slug, name, logo}`, `category_path[]`,
`returnable`, `return_days`, `warranty_text`, `seo {title, description}`.

Live fields (`price`, `stock`, `delivery`) are also available from
`GET /products/{slug}/live` for the client-side refresh described in `frontend.md`.

### Cart

```json
{
  "parcels": [
    {
      "store": { "slug": "ct-tech", "name": "ct tech", "tier": "verified" },
      "items": [ { "id": 1, "variant_id": 33, "title": "…", "image": "…", "price": 66500, "qty": 1, "in_stock": true } ],
      "subtotal_amount": 66500,
      "delivery_fee_amount": 6000
    }
  ],
  "items_count": 1,
  "subtotal_amount": 66500,
  "delivery_total_amount": 6000,
  "points": { "balance": 1200, "max_redeemable": 120, "value_amount": 1200 },
  "total_amount": 72500,
  "warnings": [ { "code": "price_changed", "item_id": 1, "old_price": 70000 } ]
}
```

### Order

`number`, `status`, `placed_at`, `payment_method: "cod"`, `address {…}`, totals (`subtotal_amount`,
`delivery_total_amount`, `points_discount_amount`, `total_amount`), `parcels[] {number, store, status,
items[], courier {name, tracking_code, tracking_url}, timeline[] {status, at, note}}`,
`can_cancel`, `can_return`.

---

## 6. Endpoints

`🔓` public · `👤` customer · `🏪` seller (owner/staff with permission) · `🛡️` admin

### 6.1 Storefront (🔓)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/home` | Homepage sections in display order (CMS) |
| GET | `/menu` | Category tree for header/mega menu |
| GET | `/categories/{slug}` | Category detail + children + breadcrumb |
| GET | `/categories/{slug}/products` | Listing with filters/facets |
| GET | `/products` | All products listing (filters) |
| GET | `/products/{slug}` | Product detail |
| GET | `/products/{slug}/live` | Fresh price, stock, delivery |
| GET | `/products/{slug}/related` | Related products |
| GET | `/products/{slug}/reviews` | Paginated reviews (`sort=recent|helpful`, `with_photos=1`) |
| GET | `/products/{slug}/questions` | Q&A |
| GET | `/search` | Search (`q` + listing params) |
| GET | `/search/suggest?q=` | Autocomplete: products, categories, stores (max 8) |
| GET | `/stores` | Store directory |
| GET | `/stores/{slug}` | Store header, about, stats |
| GET | `/stores/{slug}/products` | Store listing |
| GET | `/stores/{slug}/reviews` | Store reviews |
| GET | `/brands` · `/brands/{slug}` · `/brands/{slug}/products` | Brands |
| GET | `/campaigns/{slug}` · `/campaigns/{slug}/products` | Flash sale / campaign |
| GET | `/pages/{slug}` | CMS page |
| GET | `/blog` · `/blog/{slug}` | Blog |
| GET | `/faqs` | FAQ list |
| GET | `/zones` | Delivery zones for the location picker |
| GET | `/settings/public` | Site name, hotline, social links, feature flags |
| POST | `/track` | `{ order_number, phone }` → order status (rate-limited) |

### 6.2 Auth

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/auth/otp/send` | Send OTP (`purpose`: `login`, `checkout`, `phone_change`) |
| POST | `/auth/otp/verify` | Verify OTP and log in |
| POST | `/auth/login` | Password login (sellers/admins) |
| POST | `/auth/logout` | Log out |
| GET | `/auth/me` | Current user |

### 6.3 Customer (👤 unless noted)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/cart` | Current cart (🔓 guest carts are local; see `frontend.md`) |
| POST | `/cart/items` | `{ variant_id, qty }` add |
| PATCH | `/cart/items/{id}` | `{ qty }` |
| DELETE | `/cart/items/{id}` | Remove |
| POST | `/cart/merge` | Merge guest cart `{ items: [{variant_id, qty}] }` after login |
| POST | `/checkout/preview` | `{ address_id, use_points }` → final totals per parcel |
| POST | `/checkout/place-order` | Place COD order (needs `Idempotency-Key`) |
| POST | `/checkout/buy-now` | Single-item checkout without touching the cart |
| GET | `/orders` · `/orders/{number}` | Orders |
| POST | `/orders/{number}/cancel` | `{ parcel_numbers?, reason }` cancel all or some parcels |
| GET | `/orders/{number}/invoice` | PDF |
| GET | `/returns` · `/returns/{id}` | Returns |
| POST | `/returns` | `{ order_item_id, qty, reason, description, photos[] }` (multipart) |
| GET/POST/PATCH/DELETE | `/addresses[/{id}]` | Address book; `POST /addresses/{id}/default` |
| GET/POST/DELETE | `/wishlist[/{product_id}]` | Wishlist |
| GET | `/points` | Balance + ledger |
| GET | `/reviews/pending` | Delivered items not yet reviewed |
| POST | `/reviews` | `{ order_item_id, rating, text, photos[] }` |
| POST | `/products/{slug}/questions` | Ask a question |
| GET | `/notifications` · POST `/notifications/read-all` | Notifications |
| PATCH | `/profile` | Name, email, preferred_locale |
| POST | `/profile/phone` | Change phone (OTP) |
| DELETE | `/profile` | Request account deletion |

### 6.4 Seller (🏪)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/seller/apply` | 👤 Start application (business info) |
| POST | `/seller/apply/documents` | Upload documents (private storage) |
| GET | `/seller/apply/status` | Application status |
| GET | `/seller/dashboard` | KPIs, pending actions, chart data |
| GET/PATCH | `/seller/store` | Store profile, logo, banner, policies, pickup address |
| GET/POST | `/seller/products` | List / create (status starts `draft` or `pending_review`) |
| GET/PATCH/DELETE | `/seller/products/{id}` | Read / update / archive |
| PATCH | `/seller/products/{id}/stock` | Quick stock/price edit per variant |
| POST | `/seller/products/import` | CSV bulk upload → returns import job id |
| GET | `/seller/products/import/{id}` | Import progress + row errors |
| POST | `/seller/uploads/images` | Upload product image → returns image id + URLs |
| GET | `/seller/parcels` | Orders by status (`filter[status]`) |
| GET | `/seller/parcels/{number}` | Parcel detail |
| POST | `/seller/parcels/{number}/confirm` | pending → confirmed |
| POST | `/seller/parcels/{number}/pack` | confirmed → packed |
| POST | `/seller/parcels/{number}/ship` | `{ courier, tracking_code? }` → shipped (API couriers create consignment) |
| POST | `/seller/parcels/{number}/cancel` | `{ reason }` |
| POST | `/seller/parcels/bulk` | `{ action, numbers[] }` bulk confirm/pack |
| GET | `/seller/parcels/{number}/label` | Shipping label PDF |
| GET | `/seller/returns` · POST `/seller/returns/{id}/receive` · `/reject` | Returns |
| GET | `/seller/payouts` · `/seller/payouts/{id}` · `/seller/payouts/{id}/statement` | Payouts |
| GET | `/seller/subscription` · `/seller/subscription/invoices` | Plan and invoices |
| POST | `/seller/subscription/change-plan` | Request plan change |
| GET/POST/PATCH/DELETE | `/seller/staff[/{id}]` | Staff and permissions |
| GET | `/seller/reviews` · POST `/seller/reviews/{id}/reply` | Reviews |
| GET | `/seller/questions` · POST `/seller/questions/{id}/answer` | Q&A |
| GET | `/seller/reports/sales?from=&to=` | Sales report |

### 6.5 Admin (🛡️)

| Area | Endpoints |
| --- | --- |
| Dashboard | `GET /admin/dashboard` |
| Sellers | `GET /admin/sellers`, `GET /admin/sellers/{id}`, `POST …/approve`, `…/reject`, `…/suspend`, `…/reactivate`, `PATCH …/tier`, `PATCH …/commission`, `GET …/documents/{doc}` (signed, short-lived URL) |
| Products | `GET /admin/products`, `GET /admin/products/review-queue`, `POST …/{id}/approve`, `…/reject`, `PATCH …/{id}` |
| Catalogue | CRUD `/admin/categories` (+ `POST /admin/categories/reorder`), `/admin/brands`, `/admin/attributes` |
| Orders | `GET /admin/orders`, `GET /admin/orders/{number}`, `POST /admin/parcels/{number}/status` (override with reason), `PATCH /admin/parcels/{number}/courier` |
| COD | `GET /admin/cod-collections`, `POST /admin/cod-collections` (record courier remittance) |
| Returns | `GET /admin/returns`, `POST …/{id}/approve`, `…/reject`, `…/resolve-dispute`, `…/refund` |
| Customers | `GET /admin/customers`, `GET …/{id}`, `POST …/{id}/block`, `…/unblock`, `POST …/{id}/points` (adjust) |
| Campaigns | CRUD `/admin/campaigns`, `POST /admin/campaigns/{id}/products` (price, stock cap) |
| CMS | CRUD `/admin/home-sections` (+ reorder), `/admin/banners`, `/admin/pages`, `/admin/faqs`, `/admin/blog-posts`, `/admin/menus` |
| Reviews | `GET /admin/reviews`, `POST …/{id}/hide`, `…/show` |
| Payouts | `GET /admin/payouts`, `POST …/{id}/approve`, `…/hold`, `…/mark-paid` `{ reference }` |
| Subscriptions | CRUD `/admin/plans`, `GET /admin/subscription-invoices`, `POST …/{id}/mark-paid` |
| Settings | `GET/PATCH /admin/settings/{group}`, CRUD `/admin/zones`, `/admin/commission-rules`, `/admin/templates` |
| Reports | `GET /admin/reports/{sales|commission|payouts|cod|sellers}?from=&to=&export=csv` |
| Users | CRUD `/admin/admins`, `GET /admin/roles` |
| Audit | `GET /admin/activity-log` |

### 6.6 Webhooks (no session; signed)

| Method | Path | Source |
| --- | --- | --- |
| POST | `/webhooks/couriers/steadfast` | Steadfast status updates |
| POST | `/webhooks/couriers/pathao` | Pathao status updates |
| POST | `/webhooks/couriers/redx` | RedX status updates |

Each webhook verifies the provider's secret/signature, is idempotent (dedupe by provider event ID),
and always returns `200` quickly — processing happens in a queued job.

### 6.7 Frontend revalidation (Laravel → Next.js)

`POST https://<domain>/api/revalidate` with header `X-Revalidate-Secret` and body
`{ "tags": ["product:812", "category:44", "home"] }`. Sent by the `RevalidateFrontend` job.

If the frontend's `REVALIDATE_SECRET` is unset or empty, return **401** with `code: unauthenticated`
and perform no revalidation. With a configured secret, missing/incorrect credentials return **403**;
valid credentials with a bad body return **400**, and valid credentials/tags return **200**.

---

## 7. Rate limits

| Group | Limit |
| --- | --- |
| Public reads | 120 / min / IP |
| `otp/send` | 1 / 60 s and 5 / hour per phone; 20 / hour per IP |
| `otp/verify` | 5 attempts per OTP, then OTP is burned |
| `track` | 10 / min / IP |
| `checkout/place-order` | 5 / min / user |
| Authenticated writes | 60 / min / user |
| Admin | 300 / min / user |

---

## 8. File uploads

- `multipart/form-data`, field `photos[]` or `file`.
- Allowed: JPG, PNG, WebP (images, max 5 MB each, max 8 per product, 5 per review/return);
  PDF/JPG/PNG for seller documents (max 10 MB).
- Server converts images to WebP and returns `{ id, sm, md, lg }` URLs.

---

## 9. Changelog

| Date | Change |
| --- | --- |
| 2026-11-04 | Documented response shapes for `/home`, `/menu`, `/zones`, `/settings/public` (frontend homepage build) |
| 2026-11-04 | v1 contract drafted |