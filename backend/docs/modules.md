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

Shipments, courier booking, labels, delivery zones and fees.

## payments

Payments and refunds (COD now, bKash and Nagad later).

## returns

Return requests, pickup, refund decisions.

## sellers

Seller register, shop, members, KYC, plans, subscriptions. `kyc.py` checks NID, trade licence and payout account.

## ledger

Seller money: sales, commission, fees, balance, payouts.

## pharmacy

Prescription upload, pharmacist review, medicine rules.

## engagement

Wishlist, reviews with photos, product questions.

## support

Contact form tickets and messages (FT-T-1042).

## content

Footer pages text, home banners, home sections.

## invoices

Invoice numbers and PDF creation.

## notifications

SMS and email messages, templates, delivery log.

## admin

Admin only endpoints: KYC review, moderation, reports, audit log.

## webhooks

Courier, SMS and payment webhooks (verified, stored, then processed).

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
