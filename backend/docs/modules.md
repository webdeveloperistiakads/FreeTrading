# Modules

Each folder in `app/modules/` has the same files as `_template/`: `router.py`, `schemas.py`, `models.py`, `repository.py`, `service.py`, `dependencies.py`, `exceptions.py` and `tests/`.

## auth

OTP, password, Google sign in, sessions, refresh, logout.

## users

Profile, addresses, preferences (theme), sessions list.

## catalog

Categories (with icon key), brands, products, variants, images.

## search

Search and suggestions, keeps the Meilisearch index in sync.

## promotions

Flash sales, coupons, redemptions.

## cart

Cart and cart items (login required).

## checkout

Quote (fees and totals) and place order (idempotent).

## orders

Orders, seller orders, items, status events, public tracking. `state_machine.py` holds the allowed status moves: pending, confirmed, packed, handed, out, delivered.

## shipping

Delivery zones and fees (`delivery_zones`), `shipments` and `shipment_events`. `ShipmentsService` books a
courier (a Celery task makes the call), makes labels and applies courier news; it moves the order only
through `OrdersService.follow_courier`. The courier APIs are behind `app/integrations/couriers`.

## payments

Payment records and online payments. `service.py` keeps the records and sends money back;
`online_service.py` decides what a payment means for its order (it uses the orders module). Tables:
`payments`, `payment_problems`. Rules: [payments.md](payments.md).

## returns

`refunds` (Phase 6) and `return_requests`, `return_items` (Phase 7). `ReturnRequestsService`
(`requests_service.py`) runs the customer's return: request, the shop's decision (48 hours, then an admin),
courier pickup, receiving. Money moves only through `ReturnsService` (`refund_for_return` and `process` share
`_charge`, the one way into the ledger). Tasks: `returns.book_pickup`, `returns.text`.

## sellers

`sellers`, `seller_members`, `seller_kyc`, `seller_payout_accounts`. `SellerAccountsService`: register, shop,
documents (private storage, checked by content), review, payout accounts, team and shop messages. Every
`/seller` request gets its shop from the logged in member (`require_seller_member`), never from the URL.
Plans and subscriptions are in `PlansService`; they are switched off at launch (`PLANS_ENABLED`),
and every commission rate comes from `app/core/commission.py`.

## ledger

`seller_ledger_entries` (never changed or removed) and `payouts`. `LedgerService` writes delivery entries,
balances, weekly payouts, plan fees and corrections. Plans and subscriptions live in `sellers`.

## pharmacy

`prescriptions`, `prescription_reviews` (Phase 7). Files are in private storage (`app/core/private_files.py`
checks them by content). `PharmacyService.approved_prescriptions` is what checkout asks. The daily task
`pharmacy.daily` marks approvals that ran out and removes files 2 years after they ended.

## engagement

`wishlist_items`, `reviews`, `review_votes`, `product_questions` (Phase 7). One review for each delivered order
item. Every review change recounts the product's and the shop's stars in the same transaction, through
`CatalogService.set_rating` and `SellersService.set_rating`.

## support

`support_tickets`, `ticket_messages` (Phase 7). Numbers come from a sequence starting at FT-T-1001. Staff
replies go out by SMS, or by email when the person asked for it (`email.send_email`, `sms.send_sms`).

## content

Footer pages text, home banners, home sections.

## invoices

Invoice numbers and PDF creation.

## notifications

SMS and email messages, templates, delivery log.

## admin

The audit log, reports and the staff side of accounts (`staff_service.py`: role, permissions, the
owner; `app/core/staff_permissions.py` holds the rules). Each module keeps its own admin endpoints in `admin_router.py`, with the
rules in `admin_service.py` (or `service.py`).

Staff sign in (admin phase 2) is here too, apart from the customers' `auth`: `staff_auth_service.py`
(two steps, authenticator and recovery codes, lockout, server side sessions, step-up, invites),
`team_service.py` (owner only), `staff_router.py` (`/staff`) and `team_router.py` (`/admin`).
Tables `staff_members`, `staff_permission_overrides`, `staff_sessions`, `staff_invites`,
`staff_recovery_codes`, `staff_sign_in_attempts` (kept 180 days), `staff_settings`,
`staff_ownership_codes`. Authenticator secrets are encrypted with `STAFF_SECRET_KEY` (`core/totp.py`).

The private address (admin phase 3): `api/admin_gate.py` (the outermost middleware, the only way in),
`core/admin_address.py` (what counts as guessable, allow-list rules, the visitor's address),
`access_service.py` and `access_router.py` (`/admin/access`, owner only). Tables `admin_access`
(one row: the page path and the API's own prefix) and `admin_allowlist`. The website's half is
`frontend/src/lib/admin/front-door.ts`.

## webhooks

Courier webhooks: the secret is checked, the raw body is stored once in `webhooks_inbox`, `200` is
returned at once and the `couriers.process_webhook` task applies it (payment callbacks too: it asks the
payment company). SMS webhooks come later.

## locations

Divisions, districts and upazilas of Bangladesh with English and Bangla names, and which of them count
as Inside Dhaka. Loaded by `python -m scripts.import_locations` from `scripts/data/locations.json`;
the Inside Dhaka places are set in `scripts/data/inside_dhaka.json`. Public read endpoints under `/locations`.

## Foundation tables (Phase 1)

`audit_logs` (admin), `notifications` (notifications), `webhooks_inbox` (webhooks), `delivery_zones`
(shipping), `divisions`, `districts`, `upazilas` (locations) and `idempotency_keys` (`app/core/idempotency.py`).

## users

`users`, `user_roles`, `addresses` (saved delivery addresses, soft deleted, one default each). `phone` is empty
only for accounts made with Google. `UsersService` is the only entry point for other modules.

## auth

`user_sessions` (one row per logged in device; a refresh makes a new row and marks the old one `rotated`, which is
how a stolen refresh token is noticed). One time codes are in Redis, not a table (`otp.py`). The code is texted by the
Celery task `sms.send_sms`, queued after the commit through `core/events.py` (`auth/events.py`).
`api/deps.py` has `get_current_user`, `get_optional_user`, `require_role(...)` and `require_seller_member`.

## catalog (Phase 3)

`categories`, `brands`, `products`, `product_variants`, `product_images`, `product_attributes`, `stock_movements`.
`products.min_price_poisha` is kept in step with the cheapest variant so lists can filter and sort by price.
Cheap reads are cached under `catalog:`. Changes go through `CatalogService` (create, update, status flow
draft, pending_review, active, rejected, archived; stock with a row lock; pictures) and publish `product_changed`.

## search

No tables. `SearchService` talks to the `SearchIndex` interface (`app/integrations/search`): an in-memory fake and Meilisearch.
Handlers: `product_changed` queues `search_index.update_product_index`. Nightly `search_index.reindex_all`.

## promotions

`flash_sales`, `flash_sale_items`, `coupons`, `coupon_redemptions`. `PromotionsService.flash_prices` gives the catalog the
sale price of a variant while a sale runs. Applying coupons at checkout comes in Phase 4.

## content

`pages` (the 14 footer pages), `banners`, `home_sections`. `ContentService.home()` builds the home page from the catalog and promotions.

## sellers (Phase 5)

`sellers.name` is the shop name (`shop_name` in the API). A shop that is not `active` has
`is_active = false`, which hides its products.
