# Freya Trading: where we are

For the owner. As of 1 December 2026.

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
| 6. Admin and money | Money owed to each shop, payouts, refunds, seller plans, admin panel, reports |
| 7. Medicine and service | Prescriptions checked by a pharmacist, returns, reviews, questions, support tickets |
| 8. Launch preparation | Security tests, speed tests, backup practice, instructions for the server |

Also built after step 8: sending text messages through a Bangladesh SMS company (waiting for your
account), your company details and an optional VAT line on invoices, and bKash and Nagad payments,
which are **switched off**.

## Seller Center redesign

The Seller Center is now designed and rebuilt: a new menu, Dashboard, Orders with a side panel,
Products with a new product form, Payouts and Returns. Every older page is still there at the same
address. Only the website changed, not the system behind it or the database.

- **The design file was not on this computer**, so the screens follow the written description. Their
  look has not been compared with the design. Please compare before launch.
- Checked with made-up answers in place of the real system: 23 views at four screen widths, light and
  dark. **Not yet tried with the real system.** Pictures: [seller-center](seller-center/).

### What the system does not yet give the Seller Center (gaps)

| Screen | Missing | What the screen does now |
| --- | --- | --- |
| Dashboard | Sales per day or week | Adds up each order of the last 7 days. Hidden above 100 orders |
| Dashboard | Return rate | Return requests (rejected left out) for every 100 orders, last 30 days |
| Orders | Search; status groups | Looks through the newest orders loaded (200 at first) |
| Orders | Total of an order paid online; names and numbers of further items | Says "Paid online"; shows the first item and the total quantity |
| Orders | A tracking link | Copies the tracking code, when the courier gave one |
| Orders | A packing slip before the courier label exists | The browser prints one from the order |
| Orders | A hidden phone number | The screen hides it; the system still sends the whole number |
| Products | Category and code (SKU) in the list | Read product by product |
| Products | Changing the order or cover of saved photos | Only new photos can be reordered |
| Products | Commission rate per category | Uses the shop's own rate |
| Payouts | Payout day, next payout date | Not shown. Only the minimum payout is |
| Payouts | Statement PDF | Not shown |
| Payouts | Total of money on the way | Adds up each open order. Only the count above 100 orders |
| Payouts | Return number on a money movement | Shows the order number |
| Returns | Customer name | Read from the order |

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
| Automatic checks of the system behind the website | All 1,227 pass |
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
7. **Business rules.** Confirm commission (now 10 %), smallest payout (Tk 500), payout day (Sunday),
   return period (7 days), delivery fees (Tk 60 in Dhaka, Tk 120 outside) and seller plan prices.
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
