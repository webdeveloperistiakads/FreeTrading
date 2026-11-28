# Backend status

As of 2026-11-28. "Built" means code with tests that pass on PostgreSQL 16 with fake outside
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
| 8 Harden and launch prep | Security tests and fixes, load and flash sale tests, list indexes, restore drill, error reporting, deploy files, runbook, monitoring list, launch checklist | Nothing deployed; staging and production do not exist; online payments not started |

## Still built into the website (not from the API)

- The assistant's replies are scripted (the products it shows are real search results).
- The medicine page and the medicine band: names, packs, makers and condition filters come from
  `frontend/mock/medicines.ts`; price, stock and ordering come from the API. A new medicine of a shop
  does not appear on that page.
- Landing pages (`/lp/...`): their text is `frontend/mock/content.ts`; the product is real.
- The list of removed demo products (`frontend/mock/removed-products.json`).
- Footer and policy pages have built-in text, used when the server has no page of that name.
- The delivery fee shown before an address is chosen (cart, product page) is a copy of the backend's
  two fees in `frontend/src/lib/pricing.ts`. Checkout uses the server's price.
- "Was this article helpful?" and the newsletter box store nothing.
- Invented marketing text: the side panels of the sign up, log in and seller log in pages (seller
  count, customer quotes, example figures) and the example order card on the home page. The footer
  shows `[WHATSAPP NUMBER]` and `[DBID NUMBER]`.
- A site built with `NEXT_PUBLIC_API_URL` empty still shows the whole demo catalog from
  `frontend/mock` (browsing only). With an API, none of that data is used: a failed call shows nothing.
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
  **Sentry** receiving a report, the **Dockerfiles, compose files, nginx files and deploy workflows**,
  and any production or staging deployment.
- **Load**: only 50 users on one development computer with the stand-in Redis and in-memory search
  (`backend/scripts/loadtest/README.md`). The 200 user target is for the real server.
