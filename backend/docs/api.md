# API

## Base URL

`/api/v1` (locally `http://localhost:8010/api/v1`). Health checks are outside the version prefix: `GET /health` and `GET /health/ready`
(`/health/ready` returns 503 when the database or Redis is down and lists search and storage status).
`GET /health/deep` and `GET /metrics` are for staff only: [monitoring.md](monitoring.md).
Interactive docs (`/docs`, `/openapi.json`) only when `ENV=development`; anywhere else they are not
served at all, so no public document lists an admin route.

## Errors

Every error has the same shape:

```json
{"error": {"code": "validation_error", "message": "The request is not valid.", "details": {}, "request_id": "..."}}
```

`code` is a stable machine string (`not_found`, `validation_error`, `internal_error`, or a module code
such as `out_of_stock`). Validation errors list fields in `details.fields`. The same id is sent in the
`X-Request-ID` response header. Send your own `X-Request-ID` to trace a request.

## Pagination

Cursor based. List endpoints return `{"items": [...], "next_cursor": "..." | null}`. Pass the cursor
back as `?cursor=...`. `next_cursor` is `null` on the last page.

## Rate limits

Limits are per key (for example a phone number or IP) in a sliding window. Over the limit the API
answers `429` with a `Retry-After` header (seconds) and the usual error shape:

```json
{"error": {"code": "rate_limited", "message": "Too many requests. Try again in 57 seconds.", "details": {"retry_after_seconds": 57}, "request_id": "..."}}
```

`TRUSTED_PROXY_HOPS` (default 1) says how many of our own proxies add to `X-Forwarded-For`; the
visitor's address is taken that many places from the right, so a visitor cannot invent one.

## Idempotency-Key

Writes that create money or orders (checkout, Phase 4) require an `Idempotency-Key` header (8 to 128
characters). The same key from the same user within 24 hours returns the first response and runs the
action only once. The same key with different data answers `409 idempotency_key_reused`; a repeat while
the first call is still running answers `409 idempotency_in_progress`. If the first call failed, nothing
is stored and the retry runs normally.

## Locations (public, no login)

All three are cached for 24 hours (`Cache-Control: public, max-age=86400`). They are small reference
lists, so the whole list is returned in one page and `next_cursor` is always `null`.

| Endpoint | Notes |
| --- | --- |
| `GET /api/v1/locations/divisions` | The 8 divisions. |
| `GET /api/v1/locations/districts?division_id=` | `division_id` optional (all 64 districts without it). 404 `division_not_found`. |
| `GET /api/v1/locations/upazilas?district_id=` | `district_id` required. 404 `district_not_found`. Items have `is_inside_dhaka`. |
| `GET /api/v1/locations/areas?upazila_id=` | Neighbourhoods (Uttara, Mirpur ...) under the two Dhaka city corporations, in storefront order. `upazila_id` optional (all areas without it). 404 `upazila_not_found`. Items have `slug`, `is_inside_dhaka`, `sort_order`. Admin editing arrives in Phase 6. |

Names come in English (`name_en`, used on the site) and Bangla (`name_bn`).

## Auth

httpOnly cookies for access and refresh tokens (Phase 2).

## Accounts (Phase 2)

Everything under `/api/v1/auth` is public and rate limited. Everything under `/api/v1/me` needs a login.

**Cookies** (all SameSite=Lax; `COOKIE_DOMAIN` and `COOKIE_SECURE` come from settings, `localhost` means a host-only cookie):

| Cookie | Who can read it | Path | Lives |
| --- | --- | --- | --- |
| `freya_access` (signed token) | server only (httpOnly) | `/` | 15 minutes |
| `freya_refresh` (random, stored hashed) | server only (httpOnly) | `/api/v1/auth` | 30 days, or until the browser closes when `remember_me` is false |
| `freya_csrf` | JavaScript | `/` | same as refresh |

**CSRF.** A call that changes data (not GET/HEAD/OPTIONS) and carries a login cookie must send the
`freya_csrf` value in the `X-CSRF-Token` header, else `403 csrf_failed`. `GET /auth/csrf` issues a fresh one.
Provider callbacks under `/webhooks` are not checked. Every answer has `X-Content-Type-Options`,
`Referrer-Policy`, `frame-ancestors 'none'` (and HSTS when cookies are Secure).

| Endpoint | What it does / errors |
| --- | --- |
| `POST /auth/otp/request {phone, purpose}` | purpose `login`, `signup`, `reset_password`. 3 per phone per 15 min and 5 per hour, 20 per IP per hour, 60 s between sends (`429 rate_limited` + `Retry-After`). `404 no_account` (login), `409 phone_taken` (signup). Reset never reveals whether the number has an account. |
| `POST /auth/otp/verify {phone, code, purpose}` | login: logs in. signup: returns `signup_token` (10 min, single use). reset_password: only checks the code (used up by `/password/reset`). `400 wrong_code` (`details.attempts_left`), `400 code_expired`, 5 wrong codes: code deleted, phone blocked 10 min, `429 too_many_tries`. |
| `POST /auth/signup` | `name` (2-60 letters), `phone`, `email?`, `password?` (8+), `marketing_sms`, `accepted_terms` (must be true), `signup_token`. Creates a customer and logs in. `409 email_taken`. |
| `POST /auth/login {identifier, password, remember_me}` | identifier is phone or email. 5 tries per identifier per 15 min. `404 no_account`, `401 wrong_password`, `400 no_password`, `403 account_blocked`. |
| `POST /auth/refresh` | Rotates the refresh cookie. An old token coming back after 10 seconds ends every session of that person (`401 session_revoked`). Within 10 seconds `409 refresh_in_progress` (a second tab). |
| `POST /auth/logout`, `POST /auth/logout-all` | This device / every device. |
| `POST /auth/password/forgot {phone}`, `POST /auth/password/reset {phone, code, new_password}` | Reset logs in and ends all other sessions. |
| `POST /auth/google {id_token}` | Behind `GOOGLE_ENABLED` (else `404 google_disabled`). Links only by a verified email; a new account has no phone (`phone_verified: false`). |
| `GET /me`, `PATCH /me {name, email, marketing_sms}`, `PATCH /me/preferences {theme_pref}` | The profile. |
| `POST /me/password {current_password?, new_password}` | Current password needed only if one is set. Ends the other sessions. |
| `GET/POST /me/addresses`, `PATCH/DELETE /me/addresses/{id}`, `POST /me/addresses/{id}/default` | Up to 10 saved addresses. The first is the default. Phone must be a Bangladesh mobile. Answers include `delivery_zone` (`inside_dhaka` / `outside_dhaka`). `422 invalid_location` when division, district and upazila do not match. |
| `GET /me/sessions`, `DELETE /me/sessions/{id}` | Devices that are logged in. |
| `GET /admin/ping` | Staff with the `health` permission (`403` for others). |

In development set `DEV_FIXED_OTP=123456` in `.env` so every code is 123456 (refused outside development).
Codes live in Redis, so Redis must be running for login by code.

## Catalog, search and content (Phase 3)

All public (no login), JSON, cached in Redis for 60 seconds (`Cache-Control: public, max-age=60`). The cache is cleared when
a product, its stock, its pictures or the flash sale change. Money is integer poisha (`price_poisha`) with a ready text
(`price_display`, for example `Tk 1,250`). Only `active` products of active shops are ever shown.

| Endpoint | Notes |
| --- | --- |
| `GET /categories` | The tree (`children`), with `icon_key`, `tint`, `image_url`, `product_count`. |
| `GET /categories/{slug}` | The category, `breadcrumbs`, and the `filters` available (price range, brands, rating steps). 404 `category_not_found`. |
| `GET /products` | `category` (includes sub-categories), `brand`, `min_price`, `max_price` (poisha), `rating`, `seller`, `ids` (up to 50), `sort` = `popular` `newest` `price_asc` `price_desc` `rating`, `cursor`, `limit` (default 20, max 100). Answer `{ items, next_cursor }`. |
| `GET /products/{slug}` | Variants (stock, flash price), images (`url`, `thumb_url`, `large_url`), attributes, `about` bullets, the seller card, delivery fee and ETA inside and outside Dhaka, `needs_prescription`, the current flash price. 404 `product_not_found`. |
| `GET /products/{id}/related` | Same category, best selling first. |
| `GET /brands` | All brands with product counts. |
| `GET /home` | Hero banners, strip banners, the running flash sale (with its products), category tiles and the home sections with products, in ONE answer. |
| `GET /flash-sales/current` | The running sale (`ends_at`, `up_to_percent`, products with `flash.sold/left/max_per_order`). 404 `no_flash_sale`. |
| `GET /pages/{slug}` | A footer page (`help`, `how-to-buy`, `seller/login` ...), the text as JSON blocks. Company tokens such as `{COMPANY_HOTLINE}` are filled in; a line whose value is empty is left out. 404 `page_not_found`. |
| `GET /site-info` | Public. Company name, contacts, registration numbers (empty = hide), `vat_enabled`, `vat_rate_bps`; `bin` only with VAT on. |
| `GET /search` | `q` (typos and synonyms are handled), `category`, `brand`, `min_price`, `max_price`, `rating`, `in_stock`, `is_medicine`, `seller`, `return_days`, `sort` = `relevance` `popular` `newest` `price_asc` `price_desc` `rating`, `page`, `limit`. Answer `{ items, total, page, pages, query }`. 30 requests per 10 seconds per IP (429). |
| `GET /search/suggest?q=` | Search as you type: at most 8 entries in total, products (image and price) first, then matching categories and brands. |

**Pictures** (seller or admin): `POST /uploads/image-url { content_type, size_bytes }` gives a signed `PUT` link (5 minutes;
JPEG, PNG or WebP, up to 5 MB). Upload the file to it, then `POST /uploads/confirm { key, product_id?, alt? }` (202). A Celery
task checks the file by its content, makes 320, 800 and 1600 pixel wide WebP copies, removes all metadata, deletes the raw
upload and, for an admin, attaches it to the product. Shops attach pictures from their own screens in Phase 5.
With local storage the signed link points at `PUT /uploads/dev-put/...` on the API itself.

**Search engine.** `SEARCH_PROVIDER=fake` (default) keeps an in-memory index with the same typo, synonym and filter rules
(it fills itself from the database on the first search). `SEARCH_PROVIDER=meili` uses Meilisearch (`MEILI_URL`,
`MEILI_MASTER_KEY`). The index is updated by a Celery task whenever a product changes, and rebuilt every night at 02:00.
Synonyms live in `app/modules/search/synonyms.json`.

## Cart, checkout and orders (Phase 4)

Cart, checkout and orders need a logged in **customer**. A guest gets `401 login_required` (the site
opens the log in pop-up), an expired login `401 token_expired`, another role `403 forbidden`.

| Endpoint | What it does / errors |
| --- | --- |
| `GET /cart` | Lines grouped by shop, live prices, stock warnings, subtotal. |
| `POST /cart/items {variant_id, qty}` | Adds or increases (1 to 10). `404 product_not_found`, `409 inactive`, `409 out_of_stock`, `400 quantity_limit`. |
| `PATCH /cart/items/{id} {qty}` / `DELETE /cart/items/{id}` / `DELETE /cart` | Change, remove, empty. `404 cart_item_not_found`. |
| `POST /checkout/quote {address_id or address, coupon_code?, item_ids?}` | `address` is `{district_id, upazila_id?, area}` or `{delivery_zone}` (estimate). Returns lines per shop, delivery fee, discount, total, `problems[]`, `can_place`. `400 cart_empty`. |
| `POST /checkout/place {address_id, coupon_code?, note?, expected_total_poisha, item_ids?, payment_method?}` | **Idempotency-Key required.** `payment_method` `cod` (default), `bkash` or `nagad`; online ones need the switch on, else `404 payment_method_unavailable`, and answer with `redirect_url`. `201` with the order number. `409 total_changed` (details.quote), `409 out_of_stock / inactive / needs_prescription / sold_out / flash_limit / coupon_invalid` (details.problems, details.quote). |
| `GET /orders` | Newest first, cursor pagination. |
| `GET /orders/{number}` | Items, seller orders, timeline, courier and tracking code once shipped. `404 order_not_found`. |
| `POST /orders/{number}/cancel {reason, seller_order_number?}` | One parcel or all of them, only before the courier has them. `409 not_cancellable`. |
| `GET /orders/{number}/invoice` | `{url}` a signed link to the PDF, valid 5 minutes; builds it if missing. `503 invoice_unavailable`. |
| `POST /track {order_number, phone}` | Public, 10 per IP per 10 minutes. Timeline, courier, expected date. No name or address. Any wrong pair: `404 order_not_found`. |
| `POST /admin/seller-orders/{number}/status {status, note?, courier_name?, tracking_code?}` | Admin only, audited. Moves a parcel until sellers and couriers can (Phase 5). `409 invalid_status_move`. |

Rules: one delivery fee per order (Inside Dhaka Tk 60, Outside Dhaka Tk 120, from the address). A
voucher never discounts the delivery fee. Cancelling a parcel removes its goods and discount from
the order and from the cash to collect; the invoice is rebuilt under the same number. A parcel that is
already booked with a courier or was delivered keeps its share of the delivery fee. Stock is
reserved when the order is placed, released on cancel or return, and deducted on delivery.
Prescription medicine cannot be ordered until prescription approval exists.

## Seller Center (Phase 5)

All `/seller` endpoints need a login. Except `register`, the user must belong to a shop
(`403 not_a_seller`). The shop is taken from that membership, so another shop's product, order or
stock is `404`. Staff need a permission: `orders`, `products` or `money`
(`403 permission_missing`); `owner_only` actions: shop profile changes, documents, team.

| Endpoint | What it does / errors |
| --- | --- |
| `POST /seller/register` | New shop, status `pending_kyc`. `409 already_seller`. |
| `GET/PATCH /seller/shop`, `GET /seller/notifications` | Profile, pickup address; the shop's messages. |
| `POST /seller/kyc/upload-url` | Signed `PUT` into private storage; jpg, png or pdf, up to 8 MB. |
| `GET/PUT /seller/kyc`, `POST /seller/kyc/submit` | NID of 10 or 17 digits. `400 invalid_document`, `409 kyc_incomplete / kyc_locked`. Submit tells the admins. |
| `GET/POST /seller/payout-accounts`, `PATCH/DELETE .../{id}` | bKash, Nagad or bank. Numbers are shown masked; changes are audited. `400 invalid_payout_account`. |
| `GET/POST /seller/members`, `DELETE .../{id}` | Add by phone (the person needs an account). `404 user_not_found`, `409 already_seller / cannot_remove_owner`. |
| `GET/POST /seller/products`, `GET/PATCH/DELETE .../{id}` | Own products. Editing name, description, category, brand, prescription, attributes or pictures of an active product sends it back to review. |
| `POST .../{id}/variants`, `PATCH/DELETE .../variants/{variant_id}`, `POST .../images`, `DELETE .../images/{image_id}` | Variants and pictures. `409 sku_taken / last_variant`. |
| `POST .../{id}/submit` | To `pending_review`. `409 shop_not_active`. |
| `GET /seller/inventory`, `PATCH /seller/inventory/{variant_id} {stock, reason}` | Low stock first. Writes `stock_movements`. `409 below_reserved`. |
| `GET /seller/stats` | Today and 30 days; money is `null` without the `money` permission. |
| `GET /seller/orders?status=`, `GET .../{number}` | Own parcels only. |
| `POST .../{number}/confirm`, `/pack`, `/cancel {reason}` | Same state machine as everything else, recorded with actor `seller`. `409 invalid_status_move`. |
| `POST .../{number}/book-courier {courier, weight_grams?, note?}` | `202`. `pathao`, `steadfast`, `redx` or `manual`. `409 not_ready_to_book / pickup_address_missing / already_booked`. |
| `GET .../{number}/label` | Signed link to the label PDF. `409 label_unavailable`. |

Cash on delivery is recorded per parcel when that parcel is delivered; the order becomes paid
when every parcel is finished. A failed courier booking (or one with no answer for 15 minutes) shows
in the shop's notifications and is never sent again by itself. "Delivered" after "delivery failed"
is ignored and logged.

## Page builds are not rate limited

The website's server sends `X-Freya-Server-Key` (`SERVER_RENDER_KEY`, the same value on both
sides) and the search limits do not count it. Browsers never get the key.

## Public shop cards

`GET /sellers?cursor&limit` and `GET /sellers/{slug}`: name, rating and the numbers on a product
page, for open shops only (`404 shop_not_found`). No phone or email.

## Online payments (Phase 10)

Off unless `ONLINE_PAYMENTS_ENABLED`; every endpoint in the first table then answers
`404 payment_method_unavailable`. How it works: [payments.md](payments.md). `GET /site-info` lists
`online_payment_methods` (empty while off).

| Endpoint | What it does / errors |
| --- | --- |
| `POST /payments/{number}/return` | Own order. Asks the company what happened: `state` `paid, waiting, review, closed`. `409 payment_not_possible` for a cash order. |
| `POST /payments/{number}/retry` | A new attempt while the stock is held: `redirect_url`. `409 payment_not_possible`, `502 payment_start_failed`. |
| `POST /webhooks/payments/{bkash or nagad}` | A callback. Only the payment id is used; processing asks the company. Unknown payment: `200`, not kept. |
| `GET, POST /webhooks/fake-pay/{id}` | The pretend company's page. Never in production. |

Admins only (also while off): `GET /admin/payments`, `GET /admin/payment-problems`,
`POST /admin/payment-problems/{id}/reviewed {note}`, `POST .../refund`,
`POST /admin/payments/reconcile`. `POST /admin/refunds/{id}/process` needs `reference` only for cash
orders (`422 reference_needed`); for a paid order it sends the money (`502 payment_refund_failed`).

## Courier webhooks

`POST /webhooks/pathao|steadfast|redx`. Proof: Pathao header `X-PATHAO-Signature`, Steadfast
`Authorization: Bearer <token>`, RedX header `X-Redx-Secret` or `?token=`. Wrong or unset secret:
`401`. Body not a JSON object or over 64 KB: `400`. Otherwise `200 {"ok": true}`; the same body is
processed once. The order moves forward only; delivery marks the cash as collected once every
parcel of the order is finished. These formats are untested against the real couriers.

## Money (Phase 6)

All amounts are whole poisha; positive adds to the shop, negative takes away. When a parcel is
delivered its shop gets `sale` (goods before any voucher), `commission` (fixed when the order was
placed and booked on it: `COMMISSION_RATE_BPS`, 10 %, rounded half up; only with `PLANS_ENABLED=true`
the shop's own rate, else its plan's, comes first),
and `delivery_fee` (the courier's charge when Freya booked it). With the shop's own delivery the
shop kept the cash, so an `adjustment` takes the goods money back. These become available
`RETURN_WINDOW_DAYS` after delivery. Entries are never changed (a database trigger refuses it).

| Endpoint | What it does / errors |
| --- | --- |
| `GET /seller/balance` | Total, available, pending. Money permission. |
| `GET /seller/ledger?type&from&to` | Entries with the balance after each. |
| `GET /seller/payouts` | Own payouts, account numbers masked. |
| `GET /seller/plans`, `POST /seller/subscription {plan_id}` | The shop's commission rate; moving to a plan is for the owner (first month charged at once, then monthly; `404 plan_not_found`, `409 already_on_plan / shop_not_active`). While plans are off the list is empty and the `POST` answers `409 plans_off`. |
| `GET /seller-plans` | Public: the plans on offer (empty while plans are off). |

Weekly (`PAYOUT_WEEKDAY`, 10:00 Dhaka): every active shop with a verified account and at least
`MIN_PAYOUT_POISHA` available gets a pending payout and a `payout` entry. At most one per shop per
run day. The amount is never more than the whole balance.

## Admin (Phase 6)

Everything is under `/admin` (and `/pharmacy/prescriptions` for pharmacists). **Every route names one
permission** (`orders`, `payouts`, ...) and a level (`view` < `edit` < `approve`); the list is
[endpoint-permissions-after.md](../../docs/admin/endpoint-permissions-after.md). **The paths below are as declared; nobody can ask for them directly** (see "The private address").
Without the permission the answer is `403` with `details.permission` such as `orders:approve` and
nothing else. Every change writes an audit log row.

| Staff | What |
| --- | --- |
| Roles | `owner` (exactly one), `co_admin`, `operations`, `finance`, `support`, `pharmacist`. The old role column keeps working: an `admin` who is not the owner is a co-admin. |
| `GET /admin/me` | `id, name, role, status, owner, two_factor, must_set_up_2fa, permissions {key: level}, nav [{group, id, label}]`. The admin pages build their navigation from this. |
| Another member of staff | Blocked, signed out or given other roles by the owner alone. The owner's own account never (`409 owner_protected`). |
`POST /admin/refunds` and `POST /admin/sellers/{id}/adjustments` need an `Idempotency-Key`.

| Area | Endpoints |
| --- | --- |
| Shops | `GET /sellers`, `GET /sellers/{id}` (documents as 5 minute links), `POST .../approve, reject, suspend, reactivate`, `POST .../payout-accounts/{aid}/verify`, `PUT .../commission` |
| Shop money | `GET /sellers/{id}/balance, ledger`, `POST /sellers/{id}/adjustments` |
| Payouts | `GET /payouts`, `GET /payouts/{id}`, `POST /payouts/run`, `POST /payouts/{id}/processing, paid {reference}, failed {reason}` (failed returns the money). `409 invalid_payout_move`. |
| Refunds | `GET, POST /refunds`, `GET /refunds/{id}`, `POST .../process {reference}, cancel {reason}`. Only delivered items that came back, never more than was paid for them, never the delivery fee. Processing writes the `refund` entry and gives back the same share of the commission booked on that order (half up, never more in total than was booked) as its own `commission` entry. `409 not_delivered / item_not_returned / refund_too_large / refund_closed`. |
| Orders | `GET /orders?status&q`, `GET /orders/{number}`, `POST /orders/{number}/cancel`, `POST /seller-orders/{number}/status {status, note}` (allowed steps only; the note is required) |
| Catalog | `GET /products`, `GET /products/{id}`, `POST .../approve, reject {reason}, archive`; categories and brands CRUD |
| Marketing and pages | flash sales, coupons, banners, home sections CRUD; `GET /pages`, `GET, PUT /pages/{slug}` |
| People | `GET /users`, `GET /users/{id}`, `POST .../block, unblock, reset-sessions`, `PUT .../roles`. Never your own account; seller roles follow shop membership. |
| Plans | CRUD (`DELETE` switches a plan off). While `PLANS_ENABLED=false`, every change here and `PUT .../commission` answer `409 plans_off`; reading still works |
| Log and reports | `GET /audit?actor&entity_type&entity_id&action&from&to&cursor&limit` (`/audit-logs` is the older address), `GET /audit/export.csv` (same filters, at most 10,000 rows, itself logged), `GET /reports/summary?from&to`, `GET /reports/orders.csv, ledger.csv`. Reports read from `DATABASE_READ_URL` when set. |

## Staff sign in, sessions and the team (admin phase 2)

Staff do not use `/auth/*`: those answer a staff account as if it did not exist or the password were
wrong. Their session is the cookie `freya_staff` (httpOnly, SameSite strict, Secure in production),
sent only to the two private addresses (below). It has its own CSRF
cookie `freya_staff_csrf`, sent back in `X-CSRF-Token`. Sessions are kept on the server (hashed), end
after 30 idle minutes or 12 hours (owner's setting), at most 5 per person, and get a new token at every
step and step-up.

| Endpoint | What it does / errors |
| --- | --- |
| `POST /staff/auth/sign-in {identifier, password}` | Answers `next: code` or `enrol`. Every refusal is `401 sign_in_failed`, whatever the reason. |
| `POST /staff/auth/code {code}` or `{recovery_code}` | `401 wrong_code`; the fifth wrong try (password and codes together) locks for 15 minutes. |
| `POST /staff/auth/enrol/start`, `enrol/confirm {code}` | Secret, `otpauth` address and QR picture, once; then 10 recovery codes, once. Until then every other staff address is a missing page (`404`). |
| `POST /staff/auth/sign-out` | Ends this session. |
| `GET /staff/invite/check` (header `X-Invite-Token`) | `{valid}` and nothing about anybody. |
| `POST /staff/invite/accept {token, password, code?}` | Without `code`: checks the password, answers the setup. With `code`: finishes and signs in. `400 invite_invalid`, `422 weak_password`. |
| `GET /staff/invite/page` | **TEMPORARY** plain page to try an invite; development only. |
| `POST /admin/step-up {code}` | Good for 10 minutes in this session. Dangerous actions answer `403 step_up_required` without it. |
| `GET /admin/sessions?mine`, `POST /admin/sessions/{id}/end`, `POST /admin/sessions/end-all {staff_id?, everyone?}` | Own; the owner sees and ends everybody's. |
| `GET, PUT /admin/settings/sessions {idle_minutes 10-120, absolute_hours 1-24, reason}` | Changing: owner, with step-up. Applies from the next sign in. |
| `GET /admin/team?role&status&search&cursor`, `GET /admin/team/{id}` | Owner only. Phone masked; the detail has permissions, sessions and the last 20 audit rows. |
| `POST /admin/team {name, email, phone, role, overrides}` | Invites. The link is good 24 hours, once; the answer holds it on a development computer only. `409 email_taken, phone_taken, not_for_this_role`, `422 owner_role, unknown_role`, `503 email_not_configured`. |
| `POST /admin/team/{id}/disable, delete {reason, confirm}` | `confirm` is the person's work email. Sessions end at once. Delete is soft; email and phone are free after 90 days. |
| `POST /admin/team/{id}/enable, reset-2fa, sign-out, resend-invite {reason}`, `role {role, overrides, reason}` | `409 self_action, owner_protected, wrong_status`. |
| `POST /admin/team/transfer/start {reason}`, `confirm {email, code, reason}` | A 6 digit code by SMS to the owner (development: also in the log), 10 minutes, 5 tries. Then the old owner is a co-admin and both are signed out. |

All team changes, the transfer, session settings, payouts run, seller suspend and reactivate and
`PUT /admin/users/{id}/roles` need a step-up.

## The private address (admin phase 3)

The routes under `/admin`, `/staff` and `/pharmacy` answer any outside caller like an unknown
address. The website's server, which sends the shared `ADMIN_GATE_KEY` as `x-freya-gate-key`, asks
for the private forms: `/<admin_path>/gate/staff/...` (sign in and invite, no session needed) and
`/<api_prefix>/admin|pharmacy/...`, `/<api_prefix>/uploads/image-url|confirm`,
`/<api_prefix>/health/deep|metrics` (full session only). Anything else (no session, half session,
wrong method, bad body, address not on the allow-list, a change from another origin) is the same
`404` as for an address that never existed. `GET /internal/gate/config` and `/internal/gate/check`
serve the website's server only. `GET /admin/me` also has `link_changed_at` (the banner: the link
changed after this session signed in). Plain-words guide: [admin-access.md](../../docs/admin-access.md).

Access and security: **the owner only**, whatever permissions anybody else holds
(`403 forbidden`). "Step-up" below also needs a `reason`.

| Endpoint | What it does / errors |
| --- | --- |
| `GET /admin/access` | Masked link, last change, lockout rules, session limits, allow-list with your address and a warning, active sessions, last 20 sign-in tries. |
| `POST /admin/access/reveal-path` | The whole link. Audited (`admin.path_revealed`). |
| `POST /admin/access/change-path {reason, confirm: "CHANGE PATH"}` | Step-up. New link once; the old one is gone at once; sessions live on. 3 in 24 hours (`429 too_many_changes`), `422 confirmation_wrong`. |
| `PUT /admin/access/allow-list {enabled, reason}` | Step-up. `409 allowlist_refused` if the list does not hold your address, or live without `TRUSTED_PROXY_COUNT`. |
| `POST /admin/access/allow-list/entries {address, label, reason}` | Step-up. One address, or a range up to /24 (IPv4) or /64 (IPv6). `422 bad_address`, `409 allowlist_refused`. |
| `POST /admin/access/allow-list/entries/{id}/remove {reason}` | Step-up. Never the only entry that covers you. |
| `PUT /admin/access/session-limits {idle_minutes, absolute_hours, reason}` | Step-up. The same limits as `/admin/settings/sessions`. |

Console: `python -m scripts.show_admin_path [--reset]`, `python -m scripts.admin_allowlist_off`.

## Private files (Phase 7)

Prescriptions, return photos and ticket photos go straight to private storage: ask for an
`upload-url` (signed, one file), `PUT` the file, then send the returned `key`. The file is checked
by its content, pictures are re-drawn without camera data, and it is moved to a new key. Reading is
only through 5 minute links. `400 invalid_file`.

## Pharmacy (Phase 7)

| Endpoint | What it does / errors |
| --- | --- |
| `POST /prescriptions/upload-url {content_type, size_bytes}` | JPG, PNG or PDF, up to 10 MB. |
| `POST /prescriptions {file_key, extra_file_keys?, patient_name, notes?}` | Up to 5 pages. `409 too_many_waiting` (5 pending). |
| `GET /prescriptions`, `GET /prescriptions/{id}` | Own only. |
| `GET /pharmacy/prescriptions?status=pending` | Pharmacist or admin. Oldest first. |
| `GET /pharmacy/prescriptions/{id}` | With 5 minute file links; the view is audited. |
| `POST .../approve {expires_on, allowed_product_ids?, doctor_name?, issued_on?}` | Up to one year ahead. SMS to the customer. `400 invalid_expiry`, `409 prescription_decided`. |
| `POST .../reject {reason}` | SMS with the reason. |

Checkout answers the problem (and error) `needs_prescription` for a prescription medicine without an
approved, unexpired prescription that covers it.

## Returns (Phase 7)

| Endpoint | What it does / errors |
| --- | --- |
| `GET /returns/returnable` | Delivered items that can still be returned today. |
| `POST /returns/upload-url`, `POST /returns` | `Idempotency-Key`. `409 not_delivered, return_window_closed, not_returnable, return_quantity`; `400 photos_required` (damaged, wrong item). |
| `GET /returns`, `GET /returns/{number}` | Own only. |
| `GET /seller/returns?status`, `GET /seller/returns/{number}` | Orders permission, own shop. |
| `POST /seller/returns/{number}/approve, reject {reason}` | Within 48 hours, else `409 seller_time_over`. Approve books the courier that delivered it. |
| `POST .../book-pickup`, `POST .../received` | Received: stock back, and for a refund the refund is created and charged to the shop at once. Pay it by hand and mark it processed. |
| `GET /admin/returns?status&overdue`, `GET /admin/returns/{number}`, `POST .../approve, reject, received` | Deciding only after 48 hours (`409 seller_still_deciding`). |

The window: `RETURN_WINDOW_DAYS` (7) calendar days after delivery, Dhaka time; day 7 is allowed. For a
change of mind or size it is also never longer than the product's own return days. Medicine only when damaged.

## Wishlist, reviews, questions (Phase 7)

| Endpoint | What it does / errors |
| --- | --- |
| `GET, POST {product_id} /wishlist`, `DELETE /wishlist/{product_id}` | Login needed (`401`). At most 100. |
| `GET /products/{id}/reviews?sort=newest,helpful,rating&with_photos&cursor` | Public, with `summary`. |
| `POST /products/{id}/reviews {rating, title?, body?, photo_keys?, order_item_id?}` | `403 not_a_verified_buyer`, `409 already_reviewed`. |
| `POST /reviews/upload-url`, `POST /reviews/photos {key}` | Public pictures, resized in the background. |
| `GET /reviews/reviewable`, `GET /reviews/mine`, `POST /reviews/{id}/helpful` | |
| `GET, POST /products/{id}/questions {body}` | Reading is public. |
| `GET /seller/reviews`, `POST /seller/reviews/{id}/reply {text}` | Once (`409 already_replied`). |
| `GET /seller/questions`, `POST /seller/questions/{id}/answer {text}` | Once. |
| `GET /admin/reviews?hidden`, `POST /admin/reviews/{id}/hide {reason}, show` | Hidden reviews do not count. |

## Support (Phase 7)

| Endpoint | What it does / errors |
| --- | --- |
| `POST /support/tickets` | Public, 5 per hour per address. `website` is a honeypot. Photos need a login. |
| `POST /support/upload-url`, `GET /support/tickets`, `GET, POST /support/tickets/{number}/messages` | Own tickets. `409 ticket_closed`. |
| `GET /admin/tickets?status&assigned_to&q`, `GET /admin/ticket-staff`, `GET /admin/tickets/{number}` | Support or admin. |
| `POST /admin/tickets/{number}/reply {body}, assign {assignee_id}, status {status}` | A reply is sent by SMS or email. |
| `GET /admin/sms-messages?status=&cursor=&limit=` | Admins only. The SMS log, newest first; numbers masked, message words never stored. |
| `GET /admin/sms-messages/summary` | Admins only. `total`, `failed`, `failed_percent` and `alert` (over 5 %) for the last 15 minutes. |

## All endpoints by module

278 endpoints. `tests/security/test_route_auth.py` holds the short list of public ones; every
other one answers 401 to a visitor.

### admin (28)

- `GET /api/v1/admin/ping`
- `GET /api/v1/admin/me`
- `GET /api/v1/admin/audit`
- `GET /api/v1/admin/audit-logs`
- `GET /api/v1/admin/audit/export.csv`
- `GET /api/v1/admin/reports/summary`
- `GET /api/v1/admin/reports/orders.csv`
- `GET /api/v1/admin/reports/ledger.csv`
- `GET /api/v1/admin/sms-messages`
- `GET /api/v1/admin/sms-messages/summary`
- `GET /api/v1/admin/team`
- `POST /api/v1/admin/team`
- `POST /api/v1/admin/team/transfer/start`
- `POST /api/v1/admin/team/transfer/confirm`
- `GET /api/v1/admin/team/{staff_id}`
- `POST /api/v1/admin/team/{staff_id}/disable`
- `POST /api/v1/admin/team/{staff_id}/enable`
- `POST /api/v1/admin/team/{staff_id}/delete`
- `POST /api/v1/admin/team/{staff_id}/reset-2fa`
- `POST /api/v1/admin/team/{staff_id}/sign-out`
- `POST /api/v1/admin/team/{staff_id}/role`
- `POST /api/v1/admin/team/{staff_id}/resend-invite`
- `GET /api/v1/admin/sessions`
- `POST /api/v1/admin/sessions/end-all`
- `POST /api/v1/admin/sessions/{session_id}/end`
- `GET /api/v1/admin/settings/sessions`
- `PUT /api/v1/admin/settings/sessions`
- `POST /api/v1/admin/step-up`

### app (4)

- `GET /health`
- `GET /health/ready`
- `GET /health/deep` (staff)
- `GET /metrics` (staff)

### auth (11)

- `POST /api/v1/auth/otp/request`
- `POST /api/v1/auth/otp/verify`
- `POST /api/v1/auth/signup`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `POST /api/v1/auth/logout-all`
- `POST /api/v1/auth/password/forgot`
- `POST /api/v1/auth/password/reset`
- `POST /api/v1/auth/google`
- `GET /api/v1/auth/csrf`

### cart (5)

- `GET /api/v1/cart`
- `POST /api/v1/cart/items`
- `PATCH /api/v1/cart/items/{item_id}`
- `DELETE /api/v1/cart/items/{item_id}`
- `DELETE /api/v1/cart`

### catalog (38)

- `GET /api/v1/categories`
- `GET /api/v1/categories/{slug}`
- `GET /api/v1/products`
- `GET /api/v1/products/{slug}`
- `GET /api/v1/products/{product_id}/related`
- `GET /api/v1/brands`
- `POST /api/v1/uploads/image-url`
- `POST /api/v1/uploads/confirm`
- `PUT /api/v1/uploads/dev-put/{key:path}`
- `GET /api/v1/uploads/dev-media/{name}`
- `GET /api/v1/uploads/dev-get/{key:path}`
- `GET /api/v1/seller/products`
- `POST /api/v1/seller/products`
- `GET /api/v1/seller/products/{product_id}`
- `PATCH /api/v1/seller/products/{product_id}`
- `DELETE /api/v1/seller/products/{product_id}`
- `POST /api/v1/seller/products/{product_id}/submit`
- `POST /api/v1/seller/products/{product_id}/variants`
- `PATCH /api/v1/seller/products/{product_id}/variants/{variant_id}`
- `DELETE /api/v1/seller/products/{product_id}/variants/{variant_id}`
- `POST /api/v1/seller/products/{product_id}/images`
- `DELETE /api/v1/seller/products/{product_id}/images/{image_id}`
- `GET /api/v1/seller/inventory`
- `PATCH /api/v1/seller/inventory/{variant_id}`
- `GET /api/v1/admin/products`
- `GET /api/v1/admin/products/{product_id}`
- `POST /api/v1/admin/products/{product_id}/approve`
- `POST /api/v1/admin/products/{product_id}/reject`
- `POST /api/v1/admin/products/{product_id}/archive`
- `GET /api/v1/admin/categories`
- `POST /api/v1/admin/categories`
- `PUT /api/v1/admin/categories/{category_id}`
- `DELETE /api/v1/admin/categories/{category_id}`
- `GET /api/v1/admin/brands`
- `POST /api/v1/admin/brands`
- `PUT /api/v1/admin/brands/{brand_id}`
- `DELETE /api/v1/admin/brands/{brand_id}`
- `PUT /api/v1/seller/products/{product_id}/images/order`

### checkout (2)

- `POST /api/v1/checkout/quote`
- `POST /api/v1/checkout/place`

### content (15)

- `GET /api/v1/home`
- `GET /api/v1/site-info`
- `GET /api/v1/pages/{slug:path}`
- `GET /api/v1/flash-sales/current`
- `GET /api/v1/admin/pages`
- `GET /api/v1/admin/pages/{slug:path}`
- `PUT /api/v1/admin/pages/{slug:path}`
- `GET /api/v1/admin/banners`
- `POST /api/v1/admin/banners`
- `PUT /api/v1/admin/banners/{banner_id}`
- `DELETE /api/v1/admin/banners/{banner_id}`
- `GET /api/v1/admin/home-sections`
- `POST /api/v1/admin/home-sections`
- `PUT /api/v1/admin/home-sections/{section_id}`
- `DELETE /api/v1/admin/home-sections/{section_id}`

### engagement (19)

- `GET /api/v1/wishlist`
- `POST /api/v1/wishlist`
- `DELETE /api/v1/wishlist/{product_id}`
- `GET /api/v1/products/{product_id}/reviews`
- `POST /api/v1/products/{product_id}/reviews`
- `GET /api/v1/reviews/reviewable`
- `GET /api/v1/reviews/mine`
- `POST /api/v1/reviews/upload-url`
- `POST /api/v1/reviews/photos`
- `POST /api/v1/reviews/{review_id}/helpful`
- `GET /api/v1/products/{product_id}/questions`
- `POST /api/v1/products/{product_id}/questions`
- `GET /api/v1/seller/reviews`
- `POST /api/v1/seller/reviews/{review_id}/reply`
- `GET /api/v1/seller/questions`
- `POST /api/v1/seller/questions/{question_id}/answer`
- `GET /api/v1/admin/reviews`
- `POST /api/v1/admin/reviews/{review_id}/hide`
- `POST /api/v1/admin/reviews/{review_id}/show`

### ledger (14)

- `GET /api/v1/seller/balance`
- `GET /api/v1/seller/ledger`
- `GET /api/v1/seller/payouts`
- `POST /api/v1/seller/subscription`
- `GET /api/v1/admin/sellers/{seller_id}/balance`
- `GET /api/v1/admin/sellers/{seller_id}/ledger`
- `POST /api/v1/admin/sellers/{seller_id}/adjustments`
- `GET /api/v1/admin/payouts`
- `POST /api/v1/admin/payouts/run`
- `GET /api/v1/admin/payouts/{payout_id}`
- `POST /api/v1/admin/payouts/{payout_id}/processing`
- `POST /api/v1/admin/payouts/{payout_id}/paid`
- `POST /api/v1/admin/payouts/{payout_id}/failed`
- `GET /api/v1/seller/payouts/{payout_id}/statement`

### locations (4)

- `GET /api/v1/locations/divisions`
- `GET /api/v1/locations/districts`
- `GET /api/v1/locations/upazilas`
- `GET /api/v1/locations/areas`

### orders (15)

- `GET /api/v1/orders`
- `GET /api/v1/orders/{number}`
- `POST /api/v1/orders/{number}/cancel`
- `GET /api/v1/orders/{number}/invoice`
- `POST /api/v1/track`
- `GET /api/v1/seller/stats`
- `GET /api/v1/seller/orders`
- `GET /api/v1/seller/orders/{number}`
- `POST /api/v1/seller/orders/{number}/confirm`
- `POST /api/v1/seller/orders/{number}/pack`
- `POST /api/v1/seller/orders/{number}/cancel`
- `GET /api/v1/admin/orders`
- `GET /api/v1/admin/orders/{number}`
- `POST /api/v1/admin/orders/{number}/cancel`
- `POST /api/v1/admin/seller-orders/{number}/status`

### payments (8)

- `POST /api/v1/payments/{number}/return`
- `POST /api/v1/payments/{number}/retry`
- `POST /api/v1/webhooks/payments/{method}`
- `GET /api/v1/admin/payments`
- `POST /api/v1/admin/payments/reconcile`
- `GET /api/v1/admin/payment-problems`
- `POST /api/v1/admin/payment-problems/{problem_id}/reviewed`
- `POST /api/v1/admin/payment-problems/{problem_id}/refund`

### pharmacy (8)

- `GET /api/v1/pharmacy/prescriptions`
- `GET /api/v1/pharmacy/prescriptions/{prescription_id}`
- `POST /api/v1/pharmacy/prescriptions/{prescription_id}/approve`
- `POST /api/v1/pharmacy/prescriptions/{prescription_id}/reject`
- `POST /api/v1/prescriptions/upload-url`
- `POST /api/v1/prescriptions`
- `GET /api/v1/prescriptions`
- `GET /api/v1/prescriptions/{prescription_id}`

### promotions (8)

- `GET /api/v1/admin/flash-sales`
- `POST /api/v1/admin/flash-sales`
- `PUT /api/v1/admin/flash-sales/{sale_id}`
- `DELETE /api/v1/admin/flash-sales/{sale_id}`
- `GET /api/v1/admin/coupons`
- `POST /api/v1/admin/coupons`
- `PUT /api/v1/admin/coupons/{coupon_id}`
- `DELETE /api/v1/admin/coupons/{coupon_id}`

### returns (22)

- `POST /api/v1/returns/upload-url`
- `GET /api/v1/returns/returnable`
- `POST /api/v1/returns`
- `GET /api/v1/returns`
- `GET /api/v1/returns/{number}`
- `GET /api/v1/seller/returns`
- `GET /api/v1/seller/returns/{number}`
- `POST /api/v1/seller/returns/{number}/approve`
- `POST /api/v1/seller/returns/{number}/reject`
- `POST /api/v1/seller/returns/{number}/book-pickup`
- `POST /api/v1/seller/returns/{number}/received`
- `GET /api/v1/admin/refunds`
- `GET /api/v1/admin/refunds/{refund_id}`
- `POST /api/v1/admin/refunds`
- `POST /api/v1/admin/refunds/{refund_id}/process`
- `POST /api/v1/admin/refunds/{refund_id}/cancel`
- `GET /api/v1/admin/returns`
- `GET /api/v1/admin/returns/{number}`
- `POST /api/v1/admin/returns/{number}/approve`
- `POST /api/v1/admin/returns/{number}/reject`
- `POST /api/v1/admin/returns/{number}/received`
- `GET /api/v1/seller/returns/summary`

### search (2)

- `GET /api/v1/search`
- `GET /api/v1/search/suggest`

### sellers (31)

- `GET /api/v1/sellers`
- `GET /api/v1/sellers/{slug}`
- `GET /api/v1/seller/plans`
- `POST /api/v1/seller/register`
- `GET /api/v1/seller/shop`
- `PATCH /api/v1/seller/shop`
- `GET /api/v1/seller/notifications`
- `GET /api/v1/seller/kyc`
- `POST /api/v1/seller/kyc/upload-url`
- `PUT /api/v1/seller/kyc`
- `POST /api/v1/seller/kyc/submit`
- `GET /api/v1/seller/payout-accounts`
- `POST /api/v1/seller/payout-accounts`
- `PATCH /api/v1/seller/payout-accounts/{account_id}`
- `DELETE /api/v1/seller/payout-accounts/{account_id}`
- `GET /api/v1/seller/members`
- `POST /api/v1/seller/members`
- `DELETE /api/v1/seller/members/{member_id}`
- `GET /api/v1/seller-plans`
- `GET /api/v1/admin/sellers`
- `GET /api/v1/admin/sellers/{seller_id}`
- `POST /api/v1/admin/sellers/{seller_id}/approve`
- `POST /api/v1/admin/sellers/{seller_id}/reject`
- `POST /api/v1/admin/sellers/{seller_id}/suspend`
- `POST /api/v1/admin/sellers/{seller_id}/reactivate`
- `POST /api/v1/admin/sellers/{seller_id}/payout-accounts/{account_id}/verify`
- `PUT /api/v1/admin/sellers/{seller_id}/commission`
- `GET /api/v1/admin/plans`
- `POST /api/v1/admin/plans`
- `PUT /api/v1/admin/plans/{plan_id}`
- `DELETE /api/v1/admin/plans/{plan_id}`

### shipping (3)

- `POST /api/v1/seller/orders/{number}/book-courier`
- `GET /api/v1/seller/orders/{number}/label`
- `GET /api/v1/seller/orders/{number}/packing-slip`

### staff (8)

- `POST /api/v1/staff/auth/sign-in`
- `POST /api/v1/staff/auth/code`
- `POST /api/v1/staff/auth/enrol/start`
- `POST /api/v1/staff/auth/enrol/confirm`
- `POST /api/v1/staff/auth/sign-out`
- `GET /api/v1/staff/invite/check`
- `POST /api/v1/staff/invite/accept`
- `GET /api/v1/staff/invite/page` (TEMPORARY, development only)

### support (11)

- `GET /api/v1/admin/tickets`
- `GET /api/v1/admin/ticket-staff`
- `GET /api/v1/admin/tickets/{number}`
- `POST /api/v1/admin/tickets/{number}/reply`
- `POST /api/v1/admin/tickets/{number}/assign`
- `POST /api/v1/admin/tickets/{number}/status`
- `POST /api/v1/support/upload-url`
- `POST /api/v1/support/tickets`
- `GET /api/v1/support/tickets`
- `GET /api/v1/support/tickets/{number}/messages`
- `POST /api/v1/support/tickets/{number}/messages`

### users (17)

- `GET /api/v1/me`
- `PATCH /api/v1/me`
- `PATCH /api/v1/me/preferences`
- `POST /api/v1/me/password`
- `GET /api/v1/me/addresses`
- `POST /api/v1/me/addresses`
- `PATCH /api/v1/me/addresses/{address_id}`
- `DELETE /api/v1/me/addresses/{address_id}`
- `POST /api/v1/me/addresses/{address_id}/default`
- `GET /api/v1/me/sessions`
- `DELETE /api/v1/me/sessions/{session_id}`
- `GET /api/v1/admin/users`
- `GET /api/v1/admin/users/{user_id}`
- `POST /api/v1/admin/users/{user_id}/block`
- `POST /api/v1/admin/users/{user_id}/unblock`
- `POST /api/v1/admin/users/{user_id}/reset-sessions`
- `PUT /api/v1/admin/users/{user_id}/roles`

### webhooks (5)

- `POST /api/v1/webhooks/pathao`
- `POST /api/v1/webhooks/steadfast`
- `POST /api/v1/webhooks/redx`
- `GET /api/v1/webhooks/fake-pay/{payment_id}`
- `POST /api/v1/webhooks/fake-pay/{payment_id}`
