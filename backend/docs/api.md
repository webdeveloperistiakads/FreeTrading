# API

## Base URL

`/api/v1` (locally `http://localhost:8010/api/v1`). Health checks are outside the version prefix: `GET /health` and `GET /health/ready`
(`/health/ready` returns 503 when the database or Redis is down and lists search and storage status).
Interactive docs at `/docs` only when `ENV=development`.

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
| `POST /auth/otp/request {phone, purpose}` | purpose `login`, `signup`, `reset_password`. 3 per phone per 15 min, 10 per IP per hour, 60 s between sends (`429 rate_limited` + `Retry-After`). `404 no_account` (login), `409 phone_taken` (signup). Reset never reveals whether the number has an account. |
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
| `GET /admin/ping` | Admin only (`403` for others). The real admin routes come in Phase 6. |

In development set `DEV_FIXED_OTP=123456` in `.env` so every code is 123456 (refused outside development).
Codes live in Redis, so Redis must be running for login by code.
