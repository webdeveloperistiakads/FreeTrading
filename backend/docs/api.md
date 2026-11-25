# API

## Base URL

`/api/v1`. Health checks are outside the version prefix: `GET /health` and `GET /health/ready`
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

## Idempotency-Key

`POST` checkout (place order) requires an `Idempotency-Key` header. Repeating the same key returns the
first result and never creates a second order. (Phase 4.)

## Auth

httpOnly cookies for access and refresh tokens (Phase 2).
