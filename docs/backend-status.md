# Backend status

As of 2026-11-26. "Built" means code with tests that pass on PostgreSQL 16 with fake outside
services. See `backend/docs/api.md` for the endpoints.

| Phase | Built | Mock, temporary or missing |
| --- | --- | --- |
| 1 Foundation | App, settings, database, errors, rate limits, health, audit table | Docker files exist but have never been run here |
| 2 Accounts | Phone codes, password and Google sign in, sessions, addresses | SMS and email providers are fakes; Google sign in never tried against Google |
| 3 Catalog | Categories, products, search, flash sales, content pages, uploads | Search uses an in-memory fake; storage is local disk |
| 4 Orders | Cart, checkout, cash on delivery orders, tracking, invoices | bKash and Nagad payments |
| 5 Seller Center | Shops, documents, team, products, stock, courier booking, webhooks | Courier calls use the fake courier |
| 6 Admin and money | Ledger, payouts, refunds, plans, admin panel, reports | Payouts and refunds are paid by hand |
| 7 Pharmacy, returns, reviews, support | Prescriptions and pharmacist review, customer returns, wishlist, reviews, questions, tickets | SMS, email and reverse courier pickups use the fakes |

## Still built into the website (not from the API)

- The assistant's replies.
- The returns checker on the Returns page (made-up order ids) and the Addresses, Vouchers and
  Profile account pages.
- The earnings calculator on `/sell` uses its own copy of the plan prices.
- Built-in text and demo data are used when the API cannot be reached.
- Demo shops show seeded example "ships in 48 h" and return figures until they have real orders.
  Stars come only from real reviews.

## Never tested for real

- **Docker services**: Redis, Meilisearch, MinIO and the compose files (Docker is not installed on
  the development machine; a stand-in Redis was used).
- **Couriers**: Pathao, Steadfast and RedX calls, tokens and webhook formats.
- **SMS**: no real gateway has sent a message.
- **Email**: no real provider.
- **WeasyPrint on Windows**: its libraries are missing here, so PDFs were made with Chrome or Edge.
- **S3 / Cloudflare R2 storage**, a **database read replica**, **Celery beat** running over time,
  **Sentry**, and any production or staging deployment.
