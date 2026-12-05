# Before a real deploy

Steps: [backend/docs/runbook.md](../backend/docs/runbook.md). Owner's list:
[backend/docs/launch-checklist.md](../backend/docs/launch-checklist.md).

Set these before the first staging or production run. `backend/.env.example`,
`backend/.env.staging.example` and `frontend/.env.example` list every setting. Never commit a real
value. Nothing here has been deployed yet (see `backend-status.md`).

## Backend

| Setting | Value |
| --- | --- |
| `ENV` | `staging` or `production`. The app then refuses the placeholder `JWT_SECRET` and `DEV_FIXED_OTP`. |
| `JWT_SECRET` | A long random secret (48 or more characters). Changing it logs everybody out. |
| `STAFF_SECRET_KEY` | Another long random secret. Locks away the staff authenticator secrets; changing it makes every member of staff set two-factor up again. |
| `DATABASE_URL`, `POSTGRES_PASSWORD` | PostgreSQL 16. `DATABASE_READ_URL` only if there is a read replica. |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis 7. |
| `API_BASE_URL`, `FRONTEND_URL`, `CORS_ORIGINS` | The real https addresses. Only the Freya domains in CORS. |
| `COOKIE_DOMAIN`, `COOKIE_SECURE=true` | The shared parent domain of the site and the API. |
| `SITE_URL` | The public address printed in texts, invoices and emails. Now `https://freyatradingbd.com`, still to be confirmed. |
| `SERVER_RENDER_KEY` | A random value of 32 or more characters, **the same on the backend and the website**. |
| `STORAGE_BACKEND=s3`, `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` | Cloudflare R2 in production. |
| `S3_PUBLIC_BUCKET`, `S3_PRIVATE_BUCKET` | Bucket names (defaults `freya-public`, `freya-private`). Everything under `private/` goes to the private bucket, which must have no public access. The app does not read `S3_BUCKET`, but the staging compose file creates that bucket, so create these two yourself. |
| `CDN_BASE_URL` | Where public pictures are served from. |
| Bucket CORS (set on R2, not an app setting) | Allow `PUT` with `Content-Type` from the website's address on both buckets: browsers upload prescriptions, return photos and review photos straight to storage. |
| `SEARCH_PROVIDER=meili`, `MEILI_URL`, `MEILI_MASTER_KEY` | Then run the search reindex task once. |
| `SMS_PROVIDER=http`, `SMS_*` | Your SMS company's settings ([sms-setup.md](../backend/docs/sms-setup.md)). Never tried with a real gateway. |
| `EMAIL_PROVIDER=fake`, `EMAIL_FROM` | The real email provider is not written yet. |
| `COMPANY_*`, `VAT_ENABLED`, `VAT_RATE_BPS` | Company details and the VAT line on invoices. |
| `ONLINE_PAYMENTS_ENABLED=false` | Leave off. Turning it on needs `PAYMENT_PROVIDER=live` and the `BKASH_*` / `NAGAD_*` settings ([payments.md](../backend/docs/payments.md)). |
| `COURIERS_MODE=live` | Production refuses `fake`. Fill the Pathao, Steadfast and RedX settings and webhook secrets. The real calls were never tested. |
| `PDF_RENDERER` | `weasyprint` in the Docker image. |
| `SENTRY_DSN` | Optional error reporting. |
| `TRUSTED_PROXY_HOPS` | 1 with nginx only, 2 with a CDN in front of it. |
| `WEB_CONCURRENCY`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | Keep the connections below the database limit (runbook). |

Decided: `COMMISSION_RATE_BPS=1000` (10 %) and `PLANS_ENABLED=false`. Placeholders to confirm:
`MIN_PAYOUT_POISHA`, `RETURN_WINDOW_DAYS`, `PAYOUT_WEEKDAY`, the delivery fees.

## Website

| Setting | Value |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Needed **at build time**, with the API running: the build stops if the API cannot be reached. Without it the build uses the built-in demo data. |
| `SERVER_RENDER_KEY` | The backend's value. Server only: never prefix it with `NEXT_PUBLIC_`. |
| `CDN_BASE_URL` | The backend's value, set **at build time**. Without it uploaded pictures do not show. |
| `ADMIN_GATE_KEY` | The backend's value (32 or more random characters). Server only. The admin link itself is not a setting of the website: [admin-access.md](admin-access.md). |
| `API_INTERNAL_URL`, `ADMIN_CSP_UPLOAD_ORIGIN` | How this server reaches the API (if not the public address); the storage staff upload to. |
| `SITE_URL` | The same public address as the backend. |
| `NEXT_PUBLIC_SENTRY_DSN`, `SENTRY_DSN` | Optional error reporting (browser, website server). |

## First run

1. `alembic upgrade head`, then `python -m scripts.import_locations`. Run `scripts.seed` only if you
   want the demo shops and products. A database that already has the old footer pages gets the new
   ones with `python -m scripts.seed --pages-only` (it replaces edits made to those pages).
2. `python -m scripts.create_admin --phone 01XXXXXXXXX --name "Your Name"`.
3. Start the API, a Celery worker **and Celery beat** (courier polling, payouts, money and cleanup jobs).
4. Add a rate limit at the web server or CDN: pages rendered by the website's own server are not
   limited by the API.
