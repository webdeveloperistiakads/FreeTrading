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
