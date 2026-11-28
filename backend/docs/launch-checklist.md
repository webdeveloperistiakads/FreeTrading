# Launch checklist

Everything only the owner can do before real customers. In order.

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
- [ ] `SERVER_RENDER_KEY` (32 or more), the same on the API and the website.
- [ ] `MEILI_MASTER_KEY`, database and Redis passwords, courier webhook secrets.
- [ ] `NEXT_PUBLIC_ADMIN_PATH`: your own private address for the staff panel.

## Decide

- [ ] Commission (now 10 %), smallest payout (Tk 500), payout day (Sunday), return window (7 days),
  delivery fees (Tk 60 inside Dhaka, Tk 120 outside), plan prices.
- [ ] Who is admin, support and pharmacist. Create them with `scripts.create_admin`.
- [ ] Whether to sell medicine at launch: it needs your drug licence and a real pharmacist.

## Check the words and the paper

- [ ] Company legal name, address, phone, trade licence and tax numbers on the **invoice**.
- [ ] Footer contact details and social links. The site still shows the text `[WHATSAPP NUMBER]` and
  `[DBID NUMBER]` (`frontend/src/config/site.ts` and `frontend/src/lib/content/site.ts`).
- [ ] **Remove invented marketing claims** or replace them with true ones: "Shop from 12,000+ trusted
  sellers", the customer quotes ("Rafiq", "Nusrat") and example order, payout and rating figures on
  the sign up, log in and seller log in pages, and the example order card on the home page.
- [ ] Hide "Continue with Google" unless Google sign in is set up, and the newsletter box and
  "Was this helpful?" buttons, which store nothing.
- [ ] A lawyer reads terms, privacy, refund, shipping and seller policy.
- [ ] Remove the demo shops, products, banners and landing page (`/lp/...`) or replace them with real
  ones. Do **not** run the seed script on production.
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

- [ ] bKash and Nagad merchant accounts. The payment code comes after launch.
