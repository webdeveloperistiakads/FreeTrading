# Freya Trading: where we are

For the owner. As of 3 December 2026.

## In short

The website and the system behind it are **built and tested on one development computer**.
**Nothing is online.** No real text message, courier booking or payment has ever been made. To open
the shop you need to provide accounts and make some decisions: see the list at the end.

## What is built

| Step | What you get |
| --- | --- |
| 1. Foundation | The base of the system, its database, and protection against too many requests |
| 2. Accounts | Sign up and log in by text code or password, addresses. Google log in is prepared, not offered on the website yet |
| 3. Products | Categories, products, search, flash sales, information pages, picture uploads |
| 4. Orders | Cart, checkout, cash on delivery, order tracking, invoices |
| 5. Seller Center | Shops, their documents and staff, products, stock, courier booking |
| 6. Admin and money | Money owed to each shop, payouts, refunds, seller plans (switched off), admin panel, reports |
| 7. Medicine and service | Prescriptions checked by a pharmacist, returns, reviews, questions, support tickets |
| 8. Launch preparation | Security tests, speed tests, backup practice, instructions for the server |

Also built after step 8: sending text messages through a Bangladesh SMS company (waiting for your
account), your company details and an optional VAT line on invoices, and bKash and Nagad payments,
which are **switched off**.

## Seller Center redesign

The Seller Center is designed, rebuilt and now **checked against the real system** (2 December): a
real shop with a seller, 8 products, orders in every status, a payout and a return, walked in a real
browser. Pictures of every screen at 1280 and 360 wide, light and dark: [seller-center/real](seller-center/real/).
The earlier pictures made with made-up answers are in [seller-center](seller-center/).

- **The design file was not on this computer**, so the screens follow the written description and
  were compared with the first pictures instead. Please compare with the design before launch.
- The demo shop is made by `uv run python -m scripts.seed_seller_demo` (development only, after
  `scripts.seed`). Sign in as the seller with phone 01711000001 and a one time code.
- The real walk found 7 faults, all fixed: the dashboard listed every text message as it was sent; the
  order search box cut its words; the phone number showed `+88•••••••••11`; a product with no stock said
  "Low stock"; the return panel showed its title twice and the shop's own name instead of the customer;
  money held until the return period ended was shown nowhere; saved photos could not be put in order.
- Nothing here changes money rules, the ledger or the order flow. Every new answer only reads.
- **Commission is a flat 10 % for every product and every shop, with no monthly fee and a weekly
  payout** (your decision). The system enforces it: see "Commission and pricing" below.
- The old test staff accounts on the development computer are switched off: 6 admins and 14 support
  and pharmacist accounts (no password, signed out, blocked). No staff account there has a password
  now. A development admin is made with `uv run python -m scripts.create_dev_admin`, which asks for
  the phone and a password.
- Still to clean on the development computer: the demo shop has 3 extra test products (11 instead
  of 8).

### What the system gave the Seller Center since (filled gaps)

| Screen | Was missing | Now |
| --- | --- | --- |
| Dashboard | Sales per day | `/seller/stats` has the last 7 days, counted by the database |
| Dashboard | Return rate | `/seller/returns/summary` counts them; no list is read |
| Orders | Search; status groups | `/seller/orders` takes `q` and several `status` values |
| Orders | Total of a prepaid order; further items | Each row has the customer's total and the number of product lines |
| Orders | A tracking link | `shipment.tracking_url`, for Steadfast and RedX in live mode |
| Orders | A hidden phone number | The system hides it too, except while the parcel is packed |
| Products | Category and code in the list | In the list answer |
| Products | Order of saved photos | `PUT /seller/products/{id}/images/order`; the first is the cover |
| Payouts | Payout day, next payout date | In `/seller/balance`, from the weekly schedule setting |
| Payouts | Money on the way | In `/seller/balance`, with the number of orders |
| Returns | Customer name | In the list and in the detail |
| Orders | A packing slip made by the system | A PDF of one order, with or without a courier. The courier label has its own button |
| Payouts | Statement PDF | "Statement PDF" in the payout history: orders, commission, returns, total, account shortened |
| Payouts | Return number on a money movement | Shown for refunds of a return, from 3 December on |

### What the system still does not give (and why)

| Screen | Missing | Why | What the screen does |
| --- | --- | --- | --- |
| Orders | Tracking link for Pathao, "my own delivery", and in fake mode | Pathao's page also needs the receiver's phone; the others have no page | Copies the tracking code, when the courier gave one |
| Payouts | Return number on older money movements, and on refunds made without a return | Money records are never changed | Shows the order number |
| Payouts | A stored copy of each statement | It is made when asked for. The money records do not say which payout took which line, so it counts what became payable since the payout before, and shows what was carried over or kept back | Makes the PDF again each time |
| Products | Commission rate per category | Not wanted at launch; may come later | Shows 10 % |

The new PDFs were tried with the Chrome engine of the development computer only. Check them once on
the server, which uses another PDF engine, after your company details are filled in.

### Admin panel: phase 1 of 7 (roles, permissions, owner)

- Six staff roles (owner, co-admin, operations, finance, support, pharmacist), with the permissions of
  the design's screen list. Every admin address of the system checks one permission.
- There is exactly one owner once there is one, and the database refuses to lose them. **The
  development computer has no owner yet** (all staff accounts there are switched off): run
  `uv run python -m scripts.create_dev_admin`, and that account becomes the owner.
- The audit log now keeps who by name, the reason, the browser and system, and a coded form of the
  internet address instead of the address itself. The running system cannot change or delete it.
- Two-factor sign in is only marked as "to be set up"; phase 2 builds it. The admin pages themselves
  are unchanged, so a co-admin still sees menu items that now answer "no permission".
- Lists of who may do what: [before](admin/endpoint-permissions-before.md) and
  [after](admin/endpoint-permissions-after.md).

### Admin panel: phase 2 of 7 (team, two-factor, sessions)

- Staff sign in in two steps, password then authenticator app, with their own session (30 minutes
  idle, 12 hours at most). Staff accounts no longer work on the customer side of the site.
- The owner can invite staff and co-admins, switch them off, delete them, reset their two-factor,
  change their role and hand the ownership over. The screens for this come later; the system is ready.
- **Development sign in:** run `uv run python -m scripts.create_dev_admin` (the first run makes the
  Owner), add the printed secret to your authenticator app, or get a code with
  `uv run python -m scripts.dev_totp`. Then sign in at the panel.
- The panel's sign in page, and a small box asking for a code before dangerous actions, are plain
  **temporary** versions. So is the invite page (`/api/v1/staff/invite/page`, development only).
- **Before launch you must choose an email provider** (Amazon SES or Postmark) for invites, and set
  `STAFF_SECRET_KEY`. With the pretend provider the live system refuses to invite anybody.
- Not built: "forgot password" for staff, an alert to the owner when an account is locked, and making
  new recovery codes.

### Admin panel: phase 3 of 7 (the private address, access and security)

- The admin has a private link that only staff know and the owner can change. To anybody not signed
  in, everything under it is an ordinary missing page; `/admin` and other guesses are nothing.
- Owner-only "Access and security": show or change the link, an office internet-address allow-list,
  session limits, recent sign-in tries. **The screen for it comes later; the system is ready.**
- **If you are ever locked out**, read [admin-access.md](admin-access.md). Two commands on the
  server recover access.
- On your computer the panel is still at `/staff-desk` (development only), unless your database
  already says otherwise.
- **Before launch:** a random link (made by itself on a fresh database), the shared
  `ADMIN_GATE_KEY`, the proxy settings, and HTTPS.

### Commission and pricing

- Every new order is charged 10 % on the price of the shop's goods, not on the delivery fee.
- The system has a switch for seller plans, and it is **off**. While it is off, a shop's own rate and
  a plan's rate are kept but not used, no plan fee is charged, plan product limits do not apply, and
  the admin panel cannot set a rate or a plan.
- Orders already placed keep the commission they were placed with. A refund gives back the same share
  of what was charged.
- The public "Subscription plans" page is now "Simple pricing" at the same address. A database that
  already holds the old pages shows the new wording after
  `uv run python -m scripts.seed --pages-only` (it replaces edits made to those pages).
- Checked in a real browser on 3 December with the demo shop, at 1280 and 360 wide, light and dark:
  dashboard, Add product (Tk 1,000 gives Tk 100 commission), Payouts and its statement PDF, the shop's
  pricing screen, the Sell page, "Simple pricing" and the seller policy. Every commission shown is
  10 %, and no plan names are shown.
- **Before ever switching plans on:** end the old test subscriptions first (the daily job would
  charge each missed month), and rewrite the pricing pages, which state the flat rule.

### Database work

| Step | Meaning |
| --- | --- |
| D0 | The database is set up with separate access rights, and limits that stop a stuck task |
| D1 | The structure was checked and its faults fixed |
| D2 | Tried with a large amount of made-up data and made faster |
| D3 | The database itself refuses wrong data, such as negative stock or a shop paid twice |
| D4 | Backups, a restore test, and going back to a chosen moment. Practised here only (see below) |
| D5 | Written notes for handling many connections later. Not tried |
| D6 | A second large data test, and a fix for the flash sale and for many logins at once |
| D8 | A second, read only copy of the database for reports. Practised here only |
| D9 | The record-keeping tables are split by month, and old months are moved to files. Practised here only |
| D10 | The system can report its own health, and a list of warnings to set up |

### Backups, second copy and monthly tables: what is proven and what is not

| Step | Proven on one development computer | Still needs the real server |
| --- | --- | --- |
| D4 Backup and recovery | A backup of 4.5 million made-up rows took 33 seconds and came back complete, with the same money totals, in about 1.5 minutes. Data damaged on purpose was brought back to the moment before, in 10 seconds. When the database disk was destroyed, **the last 44 seconds of records were lost**; the aim is never more than 60 seconds. [Details](db-recovery.md) | Backups on the managed database switched on, a copy kept elsewhere, a nightly run with a warning when it fails, and a restore test there. **No real backup exists** |
| D8 Second copy for reports | With the copy stopped for a minute or running late, every report still answered (138 requests, none failed). Orders and money always use the main database. [Details](db-replica.md) | Renting a real second copy, if and when reports slow the shop. Switching to it when the main database dies is **not built** |
| D9 Monthly tables | Moving 2.5 million rows took about 1.5 minutes with nothing lost; during it, some saves waited up to 9 seconds. Old months were written to files, checked, then removed. 200 orders at once made no mistake. [Details](db-partitioning.md) | A private place to keep the old files, a monthly run to move old months, the warning if a month is missing, and a look at real size. Confirm how long each record is kept |

How long records are kept for now: admin actions 2 years, text message log 1 year, courier and
payment company messages 6 months, order and parcel history 3 years. The money records are never
removed.

## What was tested, and the numbers

All numbers come from **one ordinary Windows computer** that also ran the test itself, with stand-ins
for some outside services. A real server will give different numbers. They show that the system
works, not how fast your shop will be.

| Test | Result |
| --- | --- |
| Automatic checks of the system behind the website | All 1,335 pass |
| Automatic checks of the website itself | All 112 pass |
| 50 shoppers using the shop (without search) for 2 minutes, with 300,000 made-up orders stored | 3,711 requests, **none failed**. 95 of 100 browsing requests answered within 0.07 seconds, checkout within 0.11 seconds |
| 500 people buying 50 pieces at the same moment | Exactly **50 sold, never more**. The others were told it was sold out. Some waited 4 to 6 seconds |
| 200 orders at once, while shops were being paid and refunds made | No stock or money mistake. A few were told "busy" and worked on the next try |
| 200 people logging in at the same moment | **All got in** (before the fix many were refused). 95 of 100 within about 4 to 5 seconds. **Our aim of 1 second was not reached** on this computer |
| The helper service for speed and limits (Redis) stops working | Orders still go through, in about 2 seconds. Logging in does not work until it is back |
| Sales reports on the large data | About 1 to 2.5 seconds |
| Practice restore of a backup | The development data came back complete in about 7 seconds, and 4.5 million made-up rows in about 1.5 minutes. This was practice only |

## What is NOT done, and why

| Not done | Why | What it means |
| --- | --- | --- |
| Real backups and recovery | The tools are ready and practised; they need a real server | **Do not take real orders** before a backup has been made and restored there |
| A staging server (a private copy for testing) | Needs a hosting account | The server setup files have never been run |
| Real text messages | Need your SMS company account | Nobody can receive a login code yet |
| Real emails | Need an email service, and a developer to connect it | No email is sent |
| Real courier bookings (Pathao, Steadfast, RedX) | Need your courier accounts | Written from their instructions, never tried with them |
| Real bKash and Nagad payments | Need your merchant accounts | Switched off. Cash on delivery only |
| Your domain name | You have not given one | The system assumes freyatradingbd.com |
| The real search service and online picture storage | Need the server | Stand-ins were used |
| Warnings to your phone | Need the server | The list is written, nothing sends them yet |
| Speed test on the real server | Needs the server | Includes the login speed above |
| Largest data test | This computer has too little memory | Tested up to 300,000 orders |
| Erasing a person's data when they ask | Not built | Ask a lawyer whether you need it at launch |
| Some website text and pictures are placeholders or **invented**, such as seller numbers, ratings and customer quotes. The medicine page shows sample medicines. A few buttons do nothing | Waiting for your true facts | **Must be removed or replaced before launch** |

## What you must decide or provide, in order

1. **SMS company.** Choose one, open the account, get your sender name approved, buy credit. Approval
   takes days, so start first.
2. **Domain name.** Confirm or change freyatradingbd.com.
3. **Hosting.** Choose between one server you look after (about US$ 30 to 70 a month) and managed
   services (about US$ 100 to 250). These are rough estimates: check current prices. See the
   [hosting guide](hosting-guide.md). Say who will look after the server.
4. **Company details.** Registered name, address, phone numbers, emails, trade licence, tax numbers.
5. **Courier accounts** with Pathao, Steadfast and RedX, including their test access.
6. **Email service** for the shop's emails.
7. **Business rules.** Decided: a flat 10 % commission, no seller plans at launch. Confirm
   smallest payout (Tk 500), payout day (Sunday), return period (7 days) and delivery fees (Tk 60 in
   Dhaka, Tk 120 outside).
8. **Accountant:** whether and how to show VAT.
9. **Medicine:** sell it at launch or not. It needs your drug licence and a real pharmacist.
10. **Website content:** true facts and your own photos, or remove the invented ones. Decide about
    the sale banner, social media links and demo shops.
11. **Lawyer:** check the terms, privacy, refund, shipping and seller policies.
12. **People:** who is admin, support, pharmacist and finance, and who receives warnings at night.
13. **Test on staging** with a developer, including the backup restore, before opening.
14. **Later, after launch:** bKash and Nagad merchant accounts, if you want online payments.

The detailed checklist for your developer is
[launch-checklist.md](../backend/docs/launch-checklist.md).
