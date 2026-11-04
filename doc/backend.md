# Backend

> How the Laravel API is built: layers, domain flows, state machines, money, jobs, permissions.
> Endpoints are in `api.md`. Tables are in `db.md`. Hosting limits are in `server.md`.

---

## 1. Stack

| Concern | Choice | Notes |
| --- | --- | --- |
| Framework | **Laravel 12** | API only — no Blade pages except emails and PDFs |
| PHP | 8.3+ | Typed properties, enums, readonly classes |
| Database | MySQL 8 | InnoDB, `utf8mb4_unicode_ci` |
| Auth | Laravel Sanctum | Cookie SPA auth for web; tokens reserved for future mobile app |
| Roles & permissions | `spatie/laravel-permission` | Guard `web` for all users |
| Images | `intervention/image` v3 | Convert uploads to WebP, make `sm`/`md`/`lg` |
| PDF | `barryvdh/laravel-dompdf` | Invoices, shipping labels, payout statements |
| Excel/CSV | `maatwebsite/excel` or native CSV | Seller bulk upload, admin exports |
| Queue | `database` driver | cPanel has no Redis/Supervisor; worker via cron (see `server.md`) |
| Cache | `file` (Phase 1) → Redis (Phase 4) | Always use tags-free patterns so drivers can switch |
| Search | MySQL FULLTEXT (Phase 1) → Meilisearch (Phase 4) | Behind a `ProductSearch` interface |
| Activity log | `spatie/laravel-activitylog` | Admin/seller actions on money, orders, settings |
| Testing | Pest | Feature + unit |
| Code style | Laravel Pint | Runs on commit |
| Static analysis | Larastan level 6+ | Runs in CI |

---

## 2. Architecture

```
HTTP request
  → Middleware (SetLocale, auth:sanctum, EnsureRole, EnsureSellerActive, throttle)
    → FormRequest (validate + authorize)
      → Controller (thin: call one Action or query, return Resource)
        → Action (business logic, DB transaction, fires Events)
          → Models / Services (Courier, Pricing, Points, Sms)
        → Events → Listeners → Jobs (queued side effects)
      → API Resource (JSON shape)
  → Standard response envelope (see api.md)
```

### Layer rules

| Layer | Allowed | Not allowed |
| --- | --- | --- |
| Controller | Call one Action, simple reads, return Resource | Business rules, DB transactions, calling other controllers |
| FormRequest | Validation, `authorize()` via Policy | Side effects |
| Action | Business rules, `DB::transaction`, fire events | Returning HTTP responses, reading `request()` |
| Service | Integrations, calculations | Knowing about HTTP or the current user |
| Model | Relations, casts, scopes, small accessors | Business workflows, HTTP calls |
| Listener / Job | Side effects (SMS, email, courier sync, cache bust) | Changing order state directly (call an Action) |

An Action has one public method `handle(...)` with typed arguments and returns a model or a DTO.
Actions can call other Actions.

---

## 3. Money

- All amounts are stored as **integers in poisha** (1 ৳ = 100 poisha) in `BIGINT UNSIGNED` columns
  named `*_amount` (e.g. `subtotal_amount`). This avoids float errors in commission math.
- The API sends **both** raw poisha and a formatted string is NOT sent — the frontend formats.
  API field example: `"price": 119000` means ৳1,190.
- Percentages (commission) stored as basis points: `1250` = 12.50%.
- Rounding: commission rounds **half up to the nearest poisha**; customer-facing totals are always
  whole taka (prices are entered in whole taka, so this holds automatically).
- Use the `App\Support\Money` value object for any arithmetic; never `*` or `/` raw amounts in Actions.

---

## 4. Core domain flows

### 4.1 Checkout → order → parcels

`PlaceOrder` action (inside one DB transaction):

1. Load the cart; re-check each item: product active, store active, variant in stock, price unchanged
   (if price changed → abort with `422 cart_changed` and the new prices).
2. Lock stock rows (`SELECT … FOR UPDATE`) and decrement `stock`.
3. Group items by store → one `parcel` per store.
4. For each parcel: delivery fee from `DeliveryFeeCalculator(zone, parcel weight)`.
5. Apply Freya Points (if chosen) across the order, capped by settings.
6. Create `order`, `parcels`, `order_items` with **price snapshots** (title, variant, price, commission rate).
7. Fraud checks: phone verified by OTP, max open COD orders per phone (setting), blocklist.
8. Fire `OrderPlaced` → listeners: SMS to customer, notification to each seller, analytics CAPI event.
9. Clear the cart.

### 4.2 Parcel lifecycle (state machine)

```
pending ──seller confirms──▶ confirmed ──seller packs──▶ packed ──handover──▶ shipped
   │                            │                                              │
   │ customer/seller/admin      │ customer cancels                              ├──▶ delivered ──(7 days)──▶ completed
   │ cancels                    │ (allowed until packed)                        │
   ▼                            ▼                                              ├──▶ failed_attempt ──▶ shipped (retry, max 2)
cancelled                   cancelled                                         │
                                                                               └──▶ returned_to_seller (stock restored)
```

- Allowed transitions are defined in `App\Enums\ParcelStatus::canTransitionTo()`; any other move throws.
- Every transition writes a row to `parcel_status_histories` (who, when, from, to, note).
- `pending` parcels not confirmed within 48 h (setting) are auto-cancelled by a scheduled job and
  count against the seller's performance score.
- Order status is **derived** from its parcels (all delivered → `delivered`; some → `partially_delivered`;
  all cancelled → `cancelled`).

### 4.3 Courier

- `CourierInterface`: `createConsignment(Parcel)`, `getStatus(trackingCode)`, `cancel(trackingCode)`,
  `mapStatus(string $providerStatus): ParcelStatus`.
- Drivers: `ManualCourier` (admin/seller types waybill), `SteadfastCourier`, `PathaoCourier`, `RedxCourier`.
- `CourierManager` picks the driver per parcel (seller default → admin override).
- Status updates come from provider **webhooks** where available, plus a scheduled `SyncCourierStatuses`
  job every 30 minutes for parcels in `shipped`.
- COD collected by the courier is recorded in `cod_collections` when the courier pays the platform;
  admin reconciles in Reports.

### 4.4 Returns

`pending → approved → pickup_scheduled → received_by_seller → refunded` (or `rejected` at review,
or `disputed` if the seller rejects on receipt and admin decides).

- Customer can request only within the return window and only for returnable categories.
- Approval within 24 h target; auto-escalate to admin after 48 h.
- Refund for COD: Freya Points by default (`PointsLedgerService::credit`), or manual bKash/bank
  transfer recorded by admin.
- Commission on a returned item is reversed in the next payout.

### 4.5 Seller onboarding and status

```
draft → submitted → under_review → approved → active
                         │                       │
                         └──▶ rejected           ├──▶ suspended (admin)  ──▶ active
                                                  └──▶ inactive_unpaid (subscription) ──▶ active
```

- `active` requires: approved documents + an active (or trial) subscription.
- `inactive_unpaid` / `suspended`: store and products hidden from the storefront; Seller Center read-only
  except Subscription and Orders already in progress (sellers must still fulfil open parcels).

### 4.6 Subscription + commission (seller revenue)

- **Plans** (`subscription_plans`): price per month, product limit, commission discount (optional),
  features (e.g. staff accounts, featured slot).
- Billing: invoice generated on the 1st (or on signup); grace period (setting, default 7 days) before
  `inactive_unpaid`. In Phase 1 sellers pay manually (bKash/bank) and admin marks invoices paid;
  Phase 2 adds online payment.
- **Commission rules** resolve in this order (first match wins):
  seller + category override → seller override → category rate → global default.
- Commission is calculated per order item at order time and snapshotted; it is **charged** only when the
  parcel reaches `completed` (delivered + return window closed).

### 4.7 Payouts

- Weekly job (`GenerateWeeklyPayouts`, Sundays 02:00 Asia/Dhaka) creates one payout per seller:
  `sum(completed item value) − commission − platform fees − return reversals − unpaid subscription (optional setting)`.
- Payout states: `pending → approved → paid` (admin enters bKash/bank reference) or `on_hold`.
- Each payout has line items so sellers can see exactly which orders it covers; PDF statement available.

### 4.8 Freya Points

- Ledger-based: `points_ledger` rows (+/-); balance is the sum, cached on `users.points_balance`
  and recalculated nightly.
- Earn: on parcel `completed`, `floor(item value / earn_rate)` points (setting).
- Redeem: at checkout, max % of order (setting), value `redeem_rate` points = ৳1.
- Refund credit: from returns.
- Points expire after 12 months (setting); a nightly job writes expiry rows.

---

## 5. Authorization

Roles (spatie): `customer`, `seller_owner`, `seller_staff`, `admin_super`, `admin_manager`, `support`.

| Permission area | customer | seller_owner | seller_staff | admin_manager | support | admin_super |
| --- | --- | --- | --- | --- | --- | --- |
| Own orders, addresses, reviews | ✔ | — | — | — | — | — |
| Own store products | — | ✔ | if granted | ✔ (all) | view | ✔ |
| Own store orders / parcels | — | ✔ | if granted | ✔ (all) | ✔ (all) | ✔ |
| Own payouts / subscription | — | ✔ | — | view | — | ✔ |
| Seller approval, tiers, suspension | — | — | — | ✔ | — | ✔ |
| Catalogue (categories, brands, attributes) | — | — | — | ✔ | — | ✔ |
| Returns decisions | — | own store | if granted | ✔ | ✔ | ✔ |
| CMS, campaigns | — | — | — | ✔ | — | ✔ |
| Payouts approve / mark paid | — | — | — | — | — | ✔ |
| Settings, fees, commission, plans | — | — | — | — | — | ✔ |
| Admin users and roles | — | — | — | — | — | ✔ |

- Seller staff permissions are a per-staff list chosen by the owner: `products.manage`, `orders.manage`,
  `returns.manage`, `reviews.reply`.
- Every Seller endpoint scopes queries by `store_id` from the authenticated user — **never** from the
  request body. Policies double-check ownership.

---

## 6. Events, jobs and scheduler

### Events → listeners

| Event | Listeners |
| --- | --- |
| `OrderPlaced` | SendOrderSms, NotifySellers, SendCapiPurchase, RevalidateStock |
| `ParcelStatusChanged` | SendParcelSms (selected statuses), NotifyCustomer, RevalidateProduct |
| `ParcelCompleted` | ChargeCommission, AwardPoints |
| `ReturnApproved` | ScheduleReturnPickup, NotifySeller |
| `ProductUpdated` | ProcessImages (if changed), RevalidateFrontend |
| `SellerApproved` | SendWelcomeEmail, CreateFirstInvoice |

### Scheduled tasks (`routes/console.php`)

| Task | Schedule (Asia/Dhaka) |
| --- | --- |
| AutoCancelUnconfirmedParcels | Every 15 min |
| SyncCourierStatuses | Every 30 min |
| CompleteParcelsAfterReturnWindow | Hourly |
| EndExpiredCampaigns | Every 5 min |
| GenerateSubscriptionInvoices | Daily 00:30 |
| DeactivateUnpaidSellers | Daily 01:00 |
| GenerateWeeklyPayouts | Sunday 02:00 |
| ExpirePoints + RecalculateBalances | Daily 03:00 |
| PruneOldLogs, clean temp uploads | Daily 04:00 |
| Database backup | Daily 04:30 (see `server.md`) |

All jobs must be **idempotent**: running twice must not double-charge, double-SMS or double-award.
Use unique keys (e.g. `payouts` unique on `store_id + period_start`).

---

## 7. Notifications

| Channel | Use | Provider |
| --- | --- | --- |
| SMS | OTP, order placed, shipped, delivered, return updates | BD SMS gateway behind `SmsInterface` (choose provider; log every send) |
| Email | Seller onboarding, invoices, payouts, admin alerts; customer copies if email exists | SMTP from cPanel or a transactional service |
| Database | In-app notification bell for customers, sellers, admins | Laravel `database` channel |

- Templates are editable in Admin → Settings → Templates, with placeholders like `{order_number}`,
  in both English and Bangla. The user's `preferred_locale` decides the language.
- SMS text must fit one Unicode SMS (70 chars) for Bangla where possible.

---

## 8. Settings

Platform settings live in the `settings` table (key, value JSON, group), cached forever and busted on save.
Access through `settings('delivery.inside_dhaka_fee')`. Examples:

| Key | Example |
| --- | --- |
| `delivery.zones` | Inside Dhaka / Dhaka suburbs / Outside Dhaka with fee + ETA text |
| `order.max_open_cod_per_phone` | 3 |
| `order.auto_cancel_hours` | 48 |
| `returns.window_days` | 7 |
| `points.earn_rate`, `points.redeem_rate`, `points.max_redeem_percent` | 100, 10, 20 |
| `commission.default_bp` | 1000 (10%) |
| `subscription.grace_days` | 7 |
| `site.name`, `site.hotline`, `site.email`, `site.address` | — |

`.env` is only for secrets and infrastructure (DB, mail, API keys, URLs).

---

## 9. Caching

| What | Key | TTL / bust |
| --- | --- | --- |
| Category tree | `categories:tree:{locale}` | Forever, bust on category change |
| Homepage sections | `cms:home:{locale}` | Forever, bust on CMS save |
| Settings | `settings:all` | Forever, bust on save |
| Product detail (public part) | `product:{id}:{locale}` | 10 min, bust on product update |
| Facets for a category | `facets:category:{id}` | 10 min |

Never cache anything user-specific, stock, or cart data.
After a bust that affects public pages, dispatch `RevalidateFrontend` with the matching Next.js tags.

---

## 10. Logging and audit

- Application errors → `storage/logs/laravel-*.log` (daily, keep 14 days) + email alert to admins for
  `critical`.
- Activity log for: status changes, price/stock edits, settings, commission/plan changes, payout actions,
  role changes, logins to admin.
- Every courier API call and SMS send is logged with request/response (secrets masked).

---

## 11. Testing

- **Feature tests** for every endpoint: happy path, validation errors, wrong role, wrong store.
- **Unit tests** for: `DeliveryFeeCalculator`, `CommissionCalculator`, `Money`, status transitions,
  payout math, points math.
- Factories for every model; a `MarketplaceSeeder` builds a realistic local dataset
  (3 sellers, 50 products, 10 orders in mixed states).
- No test may call a real courier/SMS API — use fakes bound in the container.

---

## 12. Checklist for a new endpoint

- [ ] Route in the correct `routes/api/<area>.php` with middleware
- [ ] FormRequest with rules + `authorize()`
- [ ] Action for any write; transaction if more than one table changes
- [ ] API Resource for the response
- [ ] Policy check / store scoping
- [ ] Translated messages in `lang/en` and `lang/bn`
- [ ] Feature test (success, 422, 403)
- [ ] Documented in `api.md`
- [ ] Frontend revalidation tags fired if public data changed