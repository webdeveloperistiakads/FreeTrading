# Launch checklist

Everything only the owner can do before real customers. In order. How to set up the server, step by
step: [hosting-guide.md](../../docs/hosting-guide.md).

## Must be built first (needs your accounts)

The site cannot launch without the first one. Email and the courier sandbox tests are still open.

- [ ] **Real SMS gateway** (settings only, no code): pick a Bangladesh provider, open the account,
  get the sender ID approved, buy credit, fill the `SMS_*` settings and run
  `scripts.sms_check`. Follow [sms-setup.md](sms-setup.md). Until then login codes and order texts
  only go to a log, and production refuses to start with the fake provider.
- [ ] **Real email provider** (Amazon SES or similar), with the domain verified (SPF, DKIM, DMARC).
  `app/integrations/email/ses.py` is empty.
- [ ] **Courier accounts and keys** for Pathao, Steadfast and RedX. The code is written but has
  never talked to the real services: test each one in its sandbox (book, label, track, cancel,
  webhook). Production refuses the fake courier.

## Accounts and money

- [ ] Domain name (the code assumes `freyatradingbd.com` until you say otherwise) and its DNS.
- [ ] Hosting account in Singapore or Mumbai: one staging server and one production server.
- [ ] Managed PostgreSQL 16 (point-in-time recovery, 30 days of backups) and managed Redis 7.
- [ ] Cloudflare R2: buckets `freya-public` (with CDN address) and `freya-private` (no public access),
  keys, and the upload (CORS) rule.
- [ ] Where the website runs (Vercel or your server).
- [ ] Sentry account (optional) and an uptime checker.
- [ ] GitHub: environments `staging` and `production`, required reviewer on production, the SSH
  variables and secrets, then `DEPLOY_ENABLED=true`.

## Values to create (long random, never in Git)

- [ ] `JWT_SECRET` (48 or more characters), different on staging and production.
- [ ] `STAFF_SECRET_KEY` (48 or more characters), kept with the other secrets and backed up.
- [ ] `SERVER_RENDER_KEY` (32 or more), the same on the API and the website.
- [ ] `MEILI_MASTER_KEY`, database and Redis passwords, courier webhook secrets.
- [ ] `ADMIN_GATE_KEY` (32 or more), the same on the API and the website server.
- [ ] The private admin link: leave `ADMIN_PATH_DEFAULT` empty on a fresh database (or give 24+ random
      letters and digits); `python -m scripts.show_admin_path` shows it. [admin-access.md](../../docs/admin-access.md).
- [ ] `TRUSTED_PROXY_HEADER` and `TRUSTED_PROXY_COUNT` match the proxies in front of the website, the
      website is reachable only through them, and HTTPS is on.

## Decide

- [x] Commission: a flat 10 % for every shop and product, no paid plans (`PLANS_ENABLED=false`).
- [ ] Smallest payout (Tk 500), payout day (Sunday), return window (7 days), delivery fees (Tk 60
  inside Dhaka, Tk 120 outside).
- [ ] Who is admin, support and pharmacist. Create them with `scripts.create_admin`.
- [ ] Whether to sell medicine at launch: it needs your drug licence and a real pharmacist.

## Company details (backend `.env`; the website reads them from the API)

An empty value hides its line on the invoice, the footer, the footer pages, texts and emails.
Restart the API and the worker after a change; the website follows within about a minute.

| Setting | What to put | Filled |
|---|---|---|
| `COMPANY_NAME` | The name customers see (default `Freya Trading`). Keep it short: it starts every SMS | [ ] |
| `COMPANY_LEGAL_NAME` | Registered name, printed on the invoice | [ ] |
| `COMPANY_ADDRESS` | Office address (also shows the map on the contact page) | [ ] |
| `COMPANY_HOTLINE` | Support phone | [ ] |
| `COMPANY_WHATSAPP` | WhatsApp number | [ ] |
| `COMPANY_SUPPORT_EMAIL` | Customer support email | [ ] |
| `COMPANY_SELLER_EMAIL` | Seller support email | [ ] |
| `COMPANY_PRIVACY_EMAIL` | Privacy questions email | [ ] |
| `COMPANY_DBID` | Digital Business Identification number | [ ] |
| `COMPANY_TRADE_LICENCE` | Trade licence number | [ ] |
| `COMPANY_TIN` | Tax identification number | [ ] |
| `COMPANY_BIN` | VAT registration number (optional; shown only with VAT on) | [ ] |
| `VAT_ENABLED` | `true` only once your accountant says so | [ ] |
| `VAT_RATE_BPS` | `1500` = 15 % | [ ] |

Values that were written in the code before and are **no longer shown until you set them**: hotline
`+8801338-433223`, a personal Gmail address as support email, and the office address
`Road - 6/A, Sector - 04, Uttara, Dhaka - 1230, Bangladesh`. Check each before copying it. (The
invoice also had a made-up legal name, address, licence, BIN and phone; do not reuse those.)

- [ ] Ask the accountant: is VAT inside every price, including the delivery fee, as the invoice
  computes it? Turning VAT on affects new invoices only; no order total changes.
- [ ] Load the 14 footer pages on a new server: `uv run python -m scripts.seed --pages-only`
  (writes only those pages, and replaces edits made to them in the admin panel). On a database
  seeded earlier, run it once so old text is replaced.

## Check the words and the paper

- [ ] Download one invoice and read the footer, contact and legal pages: every company line is
  right. In `frontend/src/config/site.ts` set the social links (until then the three buttons go
  nowhere) and, if you have them, campaign dates, free delivery amount and warranty
  terms (an empty one hides its line). Remove the 11.11 sale banner if there is no such sale.
- [ ] **Remove invented marketing claims** or replace them with true ones: "Shop from 12,000+ trusted
  sellers", the customer quotes ("Rafiq", "Nusrat") and example order, payout and rating figures on
  the sign up, log in and seller log in pages, the example order card on the home page, the About
  page numbers ("2,400+ verified sellers", "98%", "4.8★") and its journey years, the Help page
  article counts and reply times, and the pharmacy claims ("Same-day in Dhaka"). Footer pages are
  edited in Admin > Marketing; the other texts need a developer. Full list:
  [backend-status.md](../../docs/backend-status.md).
- [ ] Replace the temporary photos in `frontend/public/images` with your own.
- [ ] Hide "Continue with Google" unless Google sign in is set up, and the newsletter box and
  "Was this helpful?" buttons, which store nothing.
- [ ] A lawyer reads terms, privacy, refund, shipping and seller policy.
- [ ] Remove the demo shops, products, banners and landing page (`/lp/...`) or replace them with real
  ones. Do **not** run the full seed script on production (`--pages-only` is safe).
- [ ] The medicine page still describes sample medicines; replace the list or hide the page.

## Test on staging, over HTTPS

- [ ] Deploy to staging; `/health/ready` is green.
- [ ] Cookies show Secure, HttpOnly (not the CSRF one) and SameSite=Lax; another website cannot call
  the API from a browser.
- [ ] A real login code arrives by SMS; a real upload and a signed download work, and the download
  link stops after 5 minutes.
- [ ] Search works with Meilisearch; an invoice PDF is made by the worker and shows Bangla correctly.
- [ ] Rollback once on purpose.
- [ ] Load test: 200 users, p95 under 300 ms browse and 800 ms checkout, no errors, flash sale of 500
  buyers for 50 pieces with exactly 50 sales.
- [ ] Restore drill on the managed database.
- [ ] Alerts from [monitoring.md](monitoring.md) exist and one test alert reaches your phone.

## Launch day

- [ ] Deploy production; `/health/ready` is green.
- [ ] Place one real cash on delivery order; see it in the Seller Center and in Admin; deliver it with
  a real courier; check the ledger.

## After launch

Online payments are built and stay **off** (`ONLINE_PAYMENTS_ENABLED=false`) until all of this is
done. Details: [payments.md](payments.md).

- [ ] bKash merchant account and sandbox: `BKASH_BASE_URL`, `BKASH_USERNAME`, `BKASH_PASSWORD`,
  `BKASH_APP_KEY`, `BKASH_APP_SECRET`.
- [ ] Nagad merchant account and sandbox: `NAGAD_BASE_URL`, `NAGAD_MERCHANT_ID`,
  `NAGAD_MERCHANT_PRIVATE_KEY`, `NAGAD_PG_PUBLIC_KEY`. Ask them to enable refunds.
- [ ] On staging with `PAYMENT_PROVIDER=live` and sandbox keys: pay, fail, cancel, pay again, let one
  time out, refund one, press Compare now. Fix the adapters where the company differs.
- [ ] Rewrite the texts that promise cash on delivery only (help, terms, refund policy, home page).
- [ ] One real small payment and its refund, then turn the switch on.
