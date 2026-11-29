# Backend status

As of 2026-11-29. "Built" means code with tests that pass on PostgreSQL 16 with fake outside
services. See `backend/docs/api.md` for the endpoints.

| Phase | Built | Mock, temporary or missing |
| --- | --- | --- |
| 1 Foundation | App, settings, database, errors, rate limits, health, audit table | Docker files exist but have never been run here |
| 2 Accounts | Phone codes, password and Google sign in, sessions, addresses | Email is a fake and no real SMS gateway is connected; Google sign in never tried against Google |
| 3 Catalog | Categories, products, search, flash sales, content pages, uploads | Search uses an in-memory fake; storage is local disk |
| 4 Orders | Cart, checkout, cash on delivery orders, tracking, invoices | Online payments came in Phase 10 |
| 5 Seller Center | Shops, documents, team, products, stock, courier booking, webhooks | Courier calls use the fake courier |
| 6 Admin and money | Ledger, payouts, refunds, plans, admin panel, reports | Payouts and refunds are paid by hand |
| 7 Pharmacy, returns, reviews, support | Prescriptions and pharmacist review, customer returns, wishlist, reviews, questions, tickets | SMS, email and reverse courier pickups use the fakes |
| 8 Harden and launch prep | Security tests and fixes, load and flash sale tests, list indexes, restore drill, error reporting, deploy files, runbook, monitoring list, launch checklist | Nothing deployed; staging and production do not exist |
| 9 SMS and company details | Generic HTTP SMS provider with retries, fallback, part counting, send log and admin page; login code limits; company details from `COMPANY_*` settings; optional VAT line on invoices | No real SMS has been sent |
| 10 Online payments | bKash and Nagad behind a switch that is **off**: unpaid orders with a stock hold, server to server checks, pay again, problem list, refunds through the company, daily comparison, admin pages ([payments.md](../backend/docs/payments.md)) | Only a pretend payment company has been used; the bKash and Nagad adapters were never tried against them; cards are not built |

## Still built into the website (not from the API)

The "phase" column names the later work that would replace each item. Phases 11 to 13 are
proposals: none of them is planned in detail or started.

- **Phase 11, content**: text and marketing that the owner should be able to edit, or must remove.
- **Phase 12, medicine data**: medicine fields in the catalog (generic name, maker, pack, condition).
- **Phase 13, extras**: a real assistant, Google sign in on the website, newsletter.

| What is built in | Where (in `frontend/`) | Replaced in |
| --- | --- | --- |
| Medicine page and medicine band: names, packs, makers, conditions, the "popular" search words and the "In stock / Low stock" tag. Price, ordering and best-seller order come from the API; category counts count the built-in list. A shop's new medicine does not appear | `mock/medicines.ts` | Phase 12 |
| Landing page text (`/lp/...`), including its countdown; the product and its reviews are real | `mock/content.ts` | Phase 11 |
| The list of removed demo products | `mock/removed-products.json` | Phase 11 (delete with the demo data) |
| Footer and policy page text, used when the server has no page of that name. Once the pages are loaded, edit them in Admin > Marketing | `src/lib/content/footer-pages.ts` | Phase 11 |
| **Invented figures in those pages** (also in the server's seeded copy): About "2,400+ verified sellers", "98% on time", "4.8★" and the journey years; Help "12 articles" style counts, "Average reply in 3 minutes", "solved in under 2 minutes"; the Sell page answer naming an 8% commission; the seller log in panel figures and the "Nusrat" quote | `src/lib/content/footer-pages.ts`, `backend/scripts/data/catalog_seed.json` | Phase 11 (check or remove before launch) |
| Help centre articles and top questions, with delivery fees written in the text | `src/lib/content/help.ts` | Phase 11 |
| Sign up and log in side panels: "12,000+ trusted sellers", the "Rafiq" quote, the example order | `src/components/auth/AuthShell.tsx` | Phase 11 (check or remove before launch) |
| "11.11 Mega Sale" banner on the home page | `messages/en.json`, `src/app/(store)/page.tsx` | Phase 11 (remove if there is no sale) |
| Values nobody has confirmed (social links, campaign dates, free delivery amount, plan price, warranty terms): empty, so their lines are hidden; the social buttons go nowhere | `src/config/site.ts` | Phase 11 |
| Example order card on the home page | `src/components/home/hero-carousel.tsx` | Phase 11 |
| Pharmacy claims such as "Same-day in Dhaka", "Checked by pharmacist · 2 min ago", "100% genuine" | `src/components/pharmacy/` | Phase 11 (check before selling medicine) |
| Delivery fees written inside help and footer texts. The fees shown on product, cart and area pickers come from the API | `src/lib/content/help.ts`, `footer-pages.ts` | Phase 11 |
| "Was this article helpful?" and the newsletter box store nothing | `src/components/info/Helpful.tsx`, `src/components/layout/footer-parts.tsx` | Phase 13 |
| "Continue with Google" only says "coming soon". The API supports Google sign in, but the website needs a Google client id and Google's script, which cannot be tried without a Google account | `src/components/auth/AuthShell.tsx` | Phase 13 |
| The assistant and "Start a chat": scripted replies (the products shown are real search results) | `src/lib/api/index.ts` (`askAssistant`) | Phase 13 |
| Earnings calculator on `/sell`: plans, fees and commission come from the API; only the slider ranges are built in | `src/components/info/SellClient.tsx` | nothing needed |
| Developer preview pages under `/dev/...`, not linked from the site | `src/app/dev/` | Phase 11 (remove) |
| A site built with `NEXT_PUBLIC_API_URL` empty shows the whole demo catalog (browsing only). With an API, none of it is used: a failed call shows nothing | `mock/` | nothing needed |

Shop stars come only from real reviews. The "ships in 48 h" and return figures of demo shops are
seeded examples in the development database until the shops have real orders; a real database has none.

## Never tested for real

- **Docker services**: Redis, Meilisearch, MinIO and the compose files (Docker is not installed on
  the development machine; a stand-in Redis was used).
- **Couriers**: Pathao, Steadfast and RedX calls, tokens and webhook formats.
- **SMS**: no real gateway has sent a message.
- **Email**: no real provider.
- **Payments**: no bKash or Nagad call, real or sandbox.
- **WeasyPrint on Windows**: its libraries are missing here, so PDFs were made with Chrome or Edge.
- **S3 / Cloudflare R2 storage**, a **database read replica**, **Celery beat** running over time,
  **Sentry** receiving a report, the **Dockerfiles, compose files, nginx files and deploy workflows**,
  and any production or staging deployment.
- **Load**: only 50 users on one development computer with the stand-in Redis and in-memory search
  (`backend/scripts/loadtest/README.md`). The 200 user target is for the real server.
