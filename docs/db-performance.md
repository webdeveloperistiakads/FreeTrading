# Database performance at scale

Measured on 2026-11-29 on one Windows development computer (16 threads, about 3 GB of free
memory), PostgreSQL 16.15. The numbers compare before with after on the same machine; they say
nothing about the launch server. Repeat them on staging.

## The data

`scripts/db_seed_scale.py`, preset `medium`, throwaway database `freya_scale` (1.4 GB; filled in
about 5 minutes; fixed random seed; resumable): 100,000 users, 510 shops, 50,141 products with
100,143 variants, 300,000 orders with 375,175 parcels and 570,154 items, 1,095,588 order status
events, 218,233 ledger entries, 13,000 payouts, 100,000 reviews, 500,000 audit rows, 100,000 SMS
log rows. Nothing is sent and no provider is called. Presets `small` and `large` exist too
(`large` was not run: this computer is too small for it to say anything useful).

```
cd backend
uv run python -m scripts.db_roles --database freya_scale --no-write-env
uv run python -m scripts.with_database freya_scale -- uv run alembic upgrade head
uv run python -m scripts.with_database freya_scale -- uv run python -m scripts.import_locations
uv run python -m scripts.with_database freya_scale -- uv run python -m scripts.seed
uv run python -m scripts.with_database freya_scale -- uv run python -m scripts.db_seed_scale --preset medium
uv run python -m scripts.with_database freya_scale -- uv run python -m scripts.db_queries --out results/before.json
```

## The important queries, before and after

`scripts/db_queries.py` calls each page inside one process (no page cache), takes its slowest
statement and runs `EXPLAIN (ANALYZE, BUFFERS)` three times (median). "Page" is the whole request
including Python; "query" is that statement alone. After tuning the same statement with the same
values is explained again; where the query itself was rewritten, the new one is. A page that did
not change can move by tens of percent between runs: that is noise.

| # | Page | Page before ms | Page after ms | Query before ms | Query after ms | Statements | What changed |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | home page | 83 | 47 | 18.89 | 0.03 | 41 | 0017 `ix_products_status_created` |
| 2 | category tree | 13 | 12 | 7.12 | 6.93 | 3 |  |
| 3 | category list | 33 | 22 | 7.45 | 6.89 | 11 |  |
| 4 | search filters | 18 | 13 | 0.11 | 0.07 | 8 |  |
| 5 | shop page | 22 | 12 | 2.72 | 0.12 | 9 | 0017 `ix_products_status_created` |
| 6 | search words | 2759 | 2669 | none | none | 0 |  |
| 7 | product page | 31 | 13 | 0.11 | 0.02 | 16 |  |
| 8 | product reviews | 15 | 9 | 0.07 | 0.05 | 5 |  |
| 9 | related products | 20 | 10 | 0.28 | 0.19 | 9 |  |
| 10 | cart | 14 | 10 | 0.02 | 0.01 | 12 |  |
| 11 | checkout quote | 19 | 14 | 0.02 | 0.01 | 17 |  |
| 12 | place order | 64 | 33 | 0.03 | 0.02 | 41 |  |
| 13 | my orders | 13 | 10 | 0.13 | 0.10 | 7 |  |
| 14 | order detail | 14 | 11 | 0.04 | 0.03 | 11 |  |
| 15 | seller order list | 22 | 17 | 7.47 | 4.93 | 6 |  |
| 16 | seller stats | 54 | 69 | 25.73 | 25.65 | 8 |  |
| 17 | ledger balance | 15 | 11 | 5.50 | 4.08 | 5 |  |
| 18 | seller ledger | 25 | 25 | 15.77 | 13.13 | 6 |  |
| 19 | seller products | 17 | 13 | 2.12 | 1.65 | 7 |  |
| 20 | admin orders | 10 | 7 | 0.06 | 0.06 | 5 |  |
| 21 | admin order search | 434 | 18 | 365.91 | 8.77 | 5 | query rewritten (UNION of ids) + 2 trigram indexes |
| 22 | admin order phone search | 72 | 13 | 64.28 | 3.84 | 5 | query rewritten + trigram index on `ship_phone` |
| 23 | admin user phone search | 24 | 9 | 15.23 | 1.18 | 5 | trigram index on `phone` |
| 24 | admin user search | 133 | 15 | 71.59 | 3.31 | 5 | e-mail searched as text + trigram indexes |
| 25 | admin product search | 11 | 8 | 2.15 | 1.85 | 4 |  |
| 26 | admin payments | 47 | 7 | 37.50 | 0.04 | 5 | 0017 `ix_payments_status_created` (replaces `ix_payments_status`) |
| 27 | admin payouts | 12 | 11 | 0.63 | 0.33 | 5 |  |
| 28 | admin audit log | 8 | 6 | 0.01 | 0.01 | 4 |  |
| 29 | admin report summary | 1475 | 916 | 160.62 | 176.41 | 13 |  |
| 30 | admin report 3 months | 1613 (failed, 500) | 1822 | 442.00 | 411.69 | 13 | bug fixed: ids passed as one array |
| 31 | admin report ledger csv | 1194 | 948 | 85.61 | 184.87 | 7 |  |
| 32 | admin report orders csv | 1494 | 699 | 26.66 | 15.57 | 5 |  |
| 33 | admin sms summary | 17 | 7 | 0.05 | 0.01 | 4 |  |

"search words" runs no SQL: without Meilisearch the development stand-in holds every product in the
API's memory and searches it in Python (see risk 6).

### Plans

| # | | Rows | Plan (scans and sorts) | Indexes used | Buffers |
| ---: | --- | ---: | --- | --- | ---: |
| 1 | before | 13 | Sort, Seq Scan products | none | 2,444 |
| 1 | after | 13 | Index Scan products | `ix_products_status_created` | 10 |
| 2 | before | 65 | Index Only Scan products | `ix_products_public_list` | 86 |
| 2 | after | 65 | Index Only Scan products | `ix_products_public_list` | 86 |
| 3 | before | 65 | Index Only Scan products | `ix_products_public_list` | 86 |
| 3 | after | 65 | Index Only Scan products | `ix_products_public_list` | 86 |
| 4 | before | 19 | Seq Scan sellers | none | 11 |
| 4 | after | 19 | Seq Scan sellers | none | 11 |
| 5 | before | 21 | Sort, Bitmap Heap Scan products | `ix_products_seller_id` | 1,365 |
| 5 | after | 21 | Index Scan products | `ix_products_status_created` | 222 |
| 7 | before | 1 | Index Scan products | `uq_products_slug` | 4 |
| 7 | after | 1 | Index Scan products | `uq_products_slug` | 4 |
| 8 | before | 20 | Bitmap Heap Scan users | `pk_users` | 80 |
| 8 | after | 20 | Bitmap Heap Scan users | `pk_users` | 80 |
| 9 | before | 8 | Incremental Sort, Index Scan products | `ix_products_sold_count` | 275 |
| 9 | after | 8 | Incremental Sort, Index Scan products | `ix_products_sold_count` | 275 |
| 10 | before | 1 | Seq Scan user_sessions | none | 1 |
| 10 | after | 1 | Seq Scan user_sessions | none | 1 |
| 11 | before | 1 | Index Scan upazilas | `pk_upazilas` | 3 |
| 11 | after | 1 | Index Scan upazilas | `pk_upazilas` | 3 |
| 12 | before | 1 | Index Scan product_variants | `pk_product_variants` | 5 |
| 12 | after | 1 | Index Scan product_variants | `pk_product_variants` | 5 |
| 13 | before | 45 | Sort, Bitmap Heap Scan order_items | `ix_order_items_seller_order_id` | 103 |
| 13 | after | 45 | Sort, Bitmap Heap Scan order_items | `ix_order_items_seller_order_id` | 103 |
| 14 | before | 3 | Sort, Index Scan order_items | `ix_order_items_seller_order_id` | 4 |
| 14 | after | 3 | Sort, Index Scan order_items | `ix_order_items_seller_order_id` | 4 |
| 15 | before | 21 | Incremental Sort, Index Scan orders, Index Scan seller_orders | `ix_orders_placed_at`, `ix_seller_orders_order_id` | 9,513 |
| 15 | after | 21 | Incremental Sort, Index Scan orders, Index Scan seller_orders | `ix_orders_placed_at`, `ix_seller_orders_order_id` | 9,530 |
| 16 | before | 1 | Bitmap Heap Scan seller_orders, Index Scan orders | `ix_orders_placed_at`, `ix_seller_orders_seller_status` | 7,986 |
| 16 | after | 1 | Bitmap Heap Scan seller_orders, Index Scan orders | `ix_orders_placed_at`, `ix_seller_orders_seller_status` | 7,987 |
| 17 | before | 1 | Bitmap Heap Scan seller_ledger_entries | `ix_ledger_entries_seller_available` | 2,292 |
| 17 | after | 1 | Bitmap Heap Scan seller_ledger_entries | `ix_ledger_entries_seller_available` | 2,292 |
| 18 | before | 21 | Sort, Bitmap Heap Scan seller_ledger_entries | `ix_ledger_entries_seller_available` | 2,292 |
| 18 | after | 21 | Sort, Bitmap Heap Scan seller_ledger_entries | `ix_ledger_entries_seller_available` | 2,292 |
| 19 | before | 21 | Sort, Bitmap Heap Scan products | `ix_products_seller_id` | 1,365 |
| 19 | after | 21 | Sort, Bitmap Heap Scan products | `ix_products_seller_id` | 1,365 |
| 20 | before | 21 | Incremental Sort, Index Scan orders | `ix_orders_placed_at` | 10 |
| 20 | after | 21 | Incremental Sort, Index Scan orders | `ix_orders_placed_at` | 11 |
| 21 | before | 1 | Incremental Sort, Index Scan orders, Seq Scan seller_orders | `ix_orders_placed_at` | 19,168 |
| 21 | after | 1 | Sort, Bitmap Heap Scan orders, Bitmap Heap Scan seller_orders | `ix_orders_number_trgm`, `ix_seller_orders_number_trgm`, `pk_orders` | 667 |
| 22 | before | 1 | Sort, Seq Scan orders | none | 9,422 |
| 22 | after | 1 | Sort, Bitmap Heap Scan orders, Index Scan orders | `ix_orders_ship_phone_trgm`, `pk_orders` | 550 |
| 23 | before | 1 | Sort, Seq Scan users | none | 2,743 |
| 23 | after | 1 | Sort, Bitmap Heap Scan users | `ix_users_phone_trgm` | 108 |
| 24 | before | 21 | Sort, Seq Scan users | none | 2,743 |
| 24 | after | 21 | Sort, Bitmap Heap Scan users | `ix_users_email_trgm`, `ix_users_name_trgm` | 839 |
| 25 | before | 0 | Sort, Bitmap Heap Scan products | `ix_products_public_list` | 1,147 |
| 25 | after | 0 | Sort, Bitmap Heap Scan products | `ix_products_public_list` | 1,147 |
| 26 | before | 21 | Sort, Bitmap Heap Scan payments | `ix_payments_status` | 4,719 |
| 26 | after | 21 | Index Scan payments | `ix_payments_status_created` | 6 |
| 27 | before | 21 | Incremental Sort, Index Scan payouts | `ix_payouts_created_at` | 453 |
| 27 | after | 21 | Incremental Sort, Index Scan payouts | `ix_payouts_created_at` | 453 |
| 28 | before | 1 | Seq Scan user_sessions | none | 1 |
| 28 | after | 1 | Seq Scan user_sessions | none | 1 |
| 29 | before | 25,981 | Seq Scan seller_orders, Index Scan orders, Index Scan order_items | `ix_order_items_seller_order_id`, `ix_orders_placed_at` | 125,949 |
| 29 | after | 25,981 | Seq Scan seller_orders, Index Scan orders, Index Scan order_items | `ix_order_items_seller_order_id`, `ix_orders_placed_at` | 125,965 |
| 30 | before | 54,361 | Seq Scan order_items, Seq Scan seller_orders, Index Scan orders | `ix_orders_placed_at` | 26,179 |
| 30 | after | 54,361 | Seq Scan order_items, Seq Scan seller_orders, Index Scan orders | `ix_orders_placed_at` | 26,180 |
| 31 | before | 5,422 | Seq Scan seller_orders | none | 8,192 |
| 31 | after | 5,422 | Seq Scan seller_orders | none | 8,192 |
| 32 | before | 20,000 | Incremental Sort, Index Scan orders | `ix_orders_placed_at` | 680 |
| 32 | after | 20,000 | Incremental Sort, Index Scan orders | `ix_orders_placed_at` | 680 |
| 33 | before | 1 | Index Scan users | `pk_users` | 4 |
| 33 | after | 1 | Index Scan users | `pk_users` | 4 |

Left as they are, on purpose:

- The report pages read a large part of `seller_orders` and `order_items`: they add up a whole
  period, so an index cannot help much (risk 3).
- Seller stats (about 25 ms), the seller ledger (about 15 ms, running balance over all of a shop's
  entries) and the category product counts (7 ms, index only, cached in normal use) use their
  indexes already.
- No other index was added: each of the eight in migration `0017` appears in a measured plan above.

## What a large database broke

- A sales report over about 3 months answered **500**: it passed one argument per variant sold,
  and a statement may carry 32,767. Fixed (`catalog/repository.py`, one array), with a test.

## Migrations on real data

`scripts/db_migration_times.py` on a copy of `freya_scale`. On an empty database all of them
together take about 5 seconds. With the data present:

| Migration | Seconds | What it does with existing rows |
| --- | ---: | --- |
| 0008 cash collected per parcel | 10.5 | fills new columns of every parcel |
| 0009 admin and money | 10.2 | fills the commission of every parcel |
| 0017 scale indexes | 4.9 to 6.8 | 8 indexes, CONCURRENTLY (writes go on) |
| 0011 phase 7 | 2.4 | new tables and indexes |
| 0012 list indexes | 1.2 | indexes (not concurrent: blocks writes meanwhile) |
| 0014 online payments | 0.6 | constraints and columns |
| 0018 integrity guards | 1.6 | new constraints, validated without blocking writes |
| 0016 audit fixes | 0.5 | concurrent index drops, checked constraints |
| all others | under 0.5 | |

0001 to 0007 make the tables, so going back that far leaves nothing to time them against. 0008 and
0009 rewrite every parcel inside one transaction: on a live database of this size that is about
10 seconds during which orders wait or fail on the 5 second lock timeout. New migrations like them
should fill in batches, as the first release of a database has no rows and is not affected.

Going back: 0014 refuses while online payments exist (on purpose), and 0001 cannot drop extensions
that an administrator created. Both only matter on a development database.

## Load test, small data and large data

`scripts/loadtest` (50 users for 2 minutes; then 500 buyers for 50 pieces at once), API with 4
uvicorn processes, stand-in Redis, no Celery worker, no nginx, pool `4 + 2` as in the production
example. The search tasks were left out (`LOADTEST_SKIP_SEARCH=1`) for both sizes. Small is the
demo data (about 150 products); large is `freya_scale`.

| | Small, run 1 | Small, run 2 | Large |
| --- | --- | --- | --- |
| Requests (about 30 per second) | 3,574 | 3,661 | 3,643 |
| Errors | 0 | 0 | 1 (a connection reset by Windows) |
| Browse p95 | 120 ms | 84 ms | 61 ms |
| Checkout p95 | 130 ms | 160 ms | 98 ms |

| Flash sale, 500 buyers, 50 pieces | Small | Large |
| --- | --- | --- |
| Sales | 50 | 50 |
| Told "out of stock" | 450 | 450 |
| Other errors | 0 | 0 |
| **Oversold** | **0** | **0** |
| p95 of "place order" | 5.2 s | 7.6 s |

At this load the size of the data made no visible difference to browsing and checkout; the spread
between the two small runs is larger than the gap to the large one. The flash sale is slower on
large data.

A first run on large data used the **development** pool defaults (`10 + 20` per process): 4
processes asked PostgreSQL for up to 120 connections of its 100, and 24 of the 500 buyers got a 500
("too many clients"). Sales were still exactly 50.

## The 5 biggest risks for growth

1. **Connections.** Processes x (`DB_POOL_SIZE` + `DB_MAX_OVERFLOW`), plus Celery, must stay below
   `max_connections` (formula in `backend/docs/runbook.md`). Past it, customers get errors, as
   above. The development defaults are only safe with one or two processes. A pooler (PgBouncer)
   is the next step.
2. **One popular item.** Every buyer of it waits for the same stock row: 7.6 s p95 here, with a
   5 s lock timeout per statement. More buyers or a slower server turns waiting into "busy, try
   again" answers. Test the flash sale on staging before a campaign.
3. **Reports** add up whole periods from the order tables and in Python: about 1 s for a month and
   2 s for 3 months here, growing with sales. Keep them on a read replica; later, daily totals in
   a summary table.
4. **A shop's balance and ledger** read all of that shop's entries every time, and the ledger only
   grows. A stored balance per shop (or monthly closing entries) will be needed for big shops.
5. **Redis down** (found while measuring, fixed afterwards): "place order" took **262 s** with
   Redis unreachable, because queuing a task retried over and over. It now takes **1.8 to 1.9 s**
   (connection refused or silent server): task results are ignored, publishing has one try with
   short timeouts, the app's Redis client stops trying for 5 s after two failures in a row, and a
   task that cannot be queued is kept in `deferred_tasks` and queued later by the beat job
   (`backend/tests/test_redis_outage.py`). Remaining: logins and login codes still need Redis.

Also: (6) search must use Meilisearch in production; the stand-in needed about 16 s to fill and
2.7 s per search with 50,000 products, and blocks the API process while it works. Meilisearch
itself was not measured.

## D6: second large-volume run (2026-11-29)

The **medium** preset again, on a new `freya_scale`. The large preset was started and stopped by the
system for low memory (this computer had about 2 to 3 GB free), after 300,000 users, 1,500 shops
and 150,000 products. So there are **no measurements above 300,000 orders**; run the large preset
on the staging server. Differences from the first run: the schema now has migrations 0018 and
0019, and `stock_movements`, `shipment_events` (400,000 rows) and `webhooks_inbox` (400,000) were
filled with realistic made-up rows so that their size per row can be measured.

### The 5 slowest statements

| # | Statement | ms | Rows | Why |
| ---: | --- | ---: | ---: | --- |
| 1 | 3 month report: sales for each variant | 581 | 54,415 | reads all order items and parcels |
| 2 | 3 month report: parcels by status | 134 | 9 | reads all parcels |
| 3 | 3 month report: sales for each shop | 112 | 500 | reads all parcels |
| 4 | 3 month report: category of each variant sold | 104 | 54,415 | reads all variants and products |
| 5 | ledger CSV: parcel numbers for 16,368 ids | 104 | 5,456 | one `IN` list; reads all parcels |

All five belong to reports (risk 3). The slowest statement of a customer page is under 12 ms.

### All pages

Times in milliseconds. "First run" is the query time measured earlier the same day. Pages that did
not change move a lot between runs on this computer (it had less free memory this time).

| Page | Page | Query | Query, first run |
| --- | ---: | ---: | ---: |
| home page | 156 | 11.64 | 0.03 |
| category tree | 23 | 9.31 | 6.93 |
| category list | 41 | 10.10 | 6.89 |
| search filters | 20 | 0.26 | 0.07 |
| shop page | 19 | 0.27 | 0.12 |
| search words | 4096 | none | none |
| product page | 84 | 0.08 | 0.02 |
| product reviews | 50 | 0.41 | 0.05 |
| related products | 52 | 0.29 | 0.19 |
| cart | 15 | 0.03 | 0.01 |
| checkout quote | 75 | 0.02 | 0.01 |
| place order | 51 | 0.02 | 0.02 |
| my orders | 16 | 0.26 | 0.10 |
| order detail | 16 | 0.02 | 0.03 |
| seller order list | 28 | 9.19 | 4.93 |
| seller stats | 80 | 31.67 | 25.65 |
| ledger balance | 20 | 6.08 | 4.08 |
| seller ledger | 36 | 22.31 | 13.13 |
| seller products | 20 | 3.12 | 1.65 |
| admin orders | 15 | 0.18 | 0.06 |
| admin order search | 26 | 12.49 | 8.77 |
| admin order phone search | 23 | 5.58 | 3.84 |
| admin user phone search | 13 | 1.91 | 1.18 |
| admin user search | 17 | 4.89 | 3.31 |
| admin product search | 12 | 3.24 | 1.85 |
| admin payments | 10 | 0.04 | 0.04 |
| admin payouts | 11 | 0.52 | 0.33 |
| admin audit log | 9 | 0.09 | 0.01 |
| admin report summary | 1176 | 61.62 | 176.41 |
| admin report 3 months | 2416 | 580.92 | 411.69 |
| admin report ledger csv | 1243 | 71.15 | 184.87 |
| admin report orders csv | 1614 | 23.20 | 15.57 |
| admin sms summary | 8 | 0.02 | 0.01 |

### Load test

50 users for 2 minutes, search left out, pool 4 + 2: 3,711 requests (31 per second), **0 errors**,
browse p95 70 ms, checkout p95 110 ms.

### Log-like tables and when to partition them

Database 2.2 GB. This was measured before D9; what is split into months since then, and what that
changed, is in [db-partitioning.md](db-partitioning.md). Nothing was partitioned at the time. The limits are rules of thumb, not
measurements: well before them, check how long vacuum and index builds take and whether the
indexes still fit in the server's memory.

| Table | Rows | MB | Index MB | Bytes a row | Partition at about | By |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `webhooks_inbox` | 400,000 | 410 | 62 | 1074 | 10 GB, about 10 million rows | old rows can go: month, 3 to 6 months kept |
| `order_status_events` | 1,095,591 | 221 | 101 | 212 | 20 GB, about 101 million rows | month |
| `shipment_events` | 400,000 | 204 | 31 | 536 | 10 GB, about 20 million rows | month |
| `audit_logs` | 500,000 | 197 | 98 | 414 | 10 GB, about 26 million rows | month; kept long, old months can be archived |
| `stock_movements` | 570,160 | 116 | 52 | 213 | 20 GB, about 101 million rows | month |
| `seller_ledger_entries` | 218,233 | 100 | 62 | 480 | 20 GB, about 45 million rows | year; never deleted |
| `sms_messages` | 100,000 | 26 | 13 | 274 | 5 GB, about 20 million rows | month; old rows can go |

Decide before D9: PostgreSQL requires the partition column in every unique index. That affects
`uq_webhooks_inbox_provider_event` and the ledger's unique `ref`, which today stop duplicates.

Other large tables:

| Table | Rows | MB | Index MB |
| --- | ---: | ---: | ---: |
| `order_items` | 570,157 | 183 | 62 |
| `orders` | 300,003 | 156 | 83 |
| `seller_orders` | 375,178 | 132 | 68 |
| `invoices` | 278,944 | 104 | 35 |
| `payments` | 300,003 | 92 | 56 |
| `reviews` | 100,000 | 49 | 30 |
| `users` | 100,001 | 48 | 26 |
| `products` | 50,141 | 36 | 17 |
| `shipments` | 100,000 | 36 | 20 |
| `addresses` | 100,000 | 34 | 15 |
| `product_variants` | 100,143 | 26 | 12 |

## The flash sale: where the time goes

`scripts/loadtest/timed_app.py` times each request. 500 buyers, 50 pieces, 4 API processes, pool
4 + 2, medium data. Means for "place order" before the change (two runs):

| Waiting for a database connection | Row lock | Other statements | Python, Redis and the rest | Total |
| ---: | ---: | ---: | ---: | ---: |
| 3.35 to 3.65 s | 0.24 to 0.25 s | 0.01 to 0.02 s | 0.14 to 0.15 s | 3.75 to 4.07 s |

- **The connections are waited for because of the row lock.** All 500 requests ran
  `SELECT ... FOR UPDATE` on the one stock row, also after it was sold out; inside the database
  that statement took 122 s in total of 128 s for everything. The 24 connections stood in that
  line, and everybody else waited for a connection.
- **Our code, changed:** "place order" first reads the free stock without a lock and refuses a
  sold out order there. Stock is still checked and reserved under the lock for every order that
  can be made (`tests/test_sold_out_without_lock.py`). The lock statement now runs 73 times and
  takes about 60 s in total.

| 500 buyers, 50 pieces | Before (2 runs) | After (4 runs) |
| --- | --- | --- |
| p95 of "place order", seen by the client | 6.3 and 6.7 s | 4.7 to 6.3 s |
| p95 inside the API | 5.4 and 5.9 s | 3.9 to 5.0 s |
| Sales, oversold | 50, 0 | 50, 0 |

The gain is real but modest, and runs differ a lot. What is left:

- The first buyers, who arrive before it is sold out, still queue on the row, and each sale holds it
  until its whole transaction (about 45 statements) ends. Reserving as the last step of the
  transaction would shorten that; it changes the lock order of checkout and was not done.
- A connection stays busy while its request waits for the Python process, which handles about 125
  requests at once here.
- The test client, the stand-in Redis, the API and PostgreSQL share one computer.
- A larger pool could not be measured then, because preparing the buyers failed on logins
  answering 503. Fixed and measured on 2026-11-30, below.

## Logins under load (2026-11-30)

200 people log in at the same moment (`scripts/loadtest/login_storm.py`), demo data (database
`freya_load`), stand-in Redis, pool 4 + 2, 4 API processes, test client and database on the same
computer.

### Why logins answered 503

1. **The password was checked on the event loop.** One argon2 check takes about 25 ms here, and the
   process did nothing else meanwhile (it stalled for seconds). Redis answers were then not read
   within 0.5 s.
2. **Two late answers switched Redis off for 5 seconds**, and the login limits answer 503 without
   Redis. In one run 68 timeouts became 869 refused requests.
3. Moving the hashing away was **not enough**. In a burst, Redis commands still took more than
   0.5 s as the API saw them (up to 1.15 s for the two of one login, with long timeouts), while a
   separate process pinging Redis saw no answer slower than 50 ms. So the delay is inside the busy
   API process; which part of it takes longest was not established.

The connection pool was not a cause: requests waited for connections, but none failed on it.

Two faults of the test setup made it look worse and are fixed or avoided: the stand-in Redis
queued only 5 new connections (Redis queues 511), and with `uvicorn --workers` on Windows a worker
froze for 60 s until new connections arrived. The cause of the freeze is not proven (it looks like
a blocking accept on the shared socket). Start one uvicorn per port on Windows and give the load
scripts all the addresses.

### What changed

- Password hashing runs in 2 threads of each process (`app/core/security.py`).
- Login gives its database connection back before the password is checked.
- Login limits and login codes wait up to 2 s for Redis; everything else still 0.5 s. With a
  silent Redis the first logins now fail after 2 s instead of 0.5 s. Orders are not affected.
- A late answer no longer counts against Redis when other commands were answered meanwhile.

### Result: no refusals, but not under 1 s

| 200 logins at once | Succeeded | p95 | Slowest |
| --- | --- | --- | --- |
| First reproduction (`--workers 4`, stand-in with 5) | 78 of 800 | 0.5 to 2.9 s | 3.1 s |
| Old code, corrected test setup (4 rounds) | 741 of 800 | 2.8 to 3.6 s | 3.8 s |
| New code (5 rounds) | **1000 of 1000** | **3.6 to 5.2 s** | 5.5 s |

| At once (new code, 3 rounds) | p95 | Slowest |
| ---: | --- | --- |
| 25 | 0.4 to 0.8 s | 0.9 s |
| 50 | 0.9 to 1.1 s | 1.2 s |

**The target of under 1 s at 200 was not reached, and cannot be on this computer:**

- It checks only about 75 to 100 passwords a second, with 4 threads or 16, in one process or many,
  so 200 take at least 2 s. Memory is the limit (argon2 uses 19 MiB; this computer copied 2.1 GiB
  a second), and work that stays in the processor cache ran about 4 to 8 times faster.
- With the password hashes replaced by nearly free ones (a diagnosis only), 200 logins still took
  1.2 to 1.9 s.

The hashing settings are the OWASP minimum and were **not** weakened. The other settings OWASP
lists cost about the same here. **Open:** run `login_storm` on the launch server, with real Redis
and the load test on another computer. The login limit of 30 per address per 15 minutes is
unchanged.

## Flash sale with a larger connection pool (2026-11-30)

500 buyers, 50 pieces, demo data, 4 API processes, three runs of each size in turn. Not
comparable with the medium data numbers above. All 9 runs: 50 sales, 450 "out of stock", no other
error, 0 oversold, every buyer logged in.

| Pool + overflow (connections in all) | p95 of "place order" | Median | Mean wait for a connection | p95 wait for the row lock |
| --- | --- | ---: | --- | --- |
| 4 + 2 (24) | 4.4, 4.1, 5.2 s | 4.4 s | 2.1 to 2.7 s | 0.2 to 0.5 s |
| 8 + 4 (48) | 6.1, 4.7, 5.0 s | 5.0 s | 2.1 to 3.1 s | 2.3 to 3.8 s |
| 15 + 5 (80) | 5.6, 6.0, 5.3 s | 5.6 s | 2.3 to 2.7 s | 4.0 to 4.7 s |

**A larger pool did not help.** The wait moved from the pool to the row lock: more requests stand
in line for the one stock row. With 80 connections the longest a request waited for its locks
was 4.6 to 5.2 s (all its lock statements together), close to the 5 s timeout of one statement. Keep 4 + 2. The ranges overlap and
there are only three runs of each, so read it as "no gain", not as an exact loss.

## The connection reset in the first large load test

One `GET categories` of 3,643 requests ended in "connection reset by peer" (Windows 10054).
**The cause is not established.** The API logged no error and no request over 1 s during the normal
load, and the repeat above (3,711 requests) had no failure. One possibility, not shown: uvicorn
closes an idle connection after 5 s by default just as the client uses it again; production's
gunicorn keeps it 65 s (`docker/gunicorn_conf.py`), so run load tests with
`--timeout-keep-alive 65`. The repeat also logged `OSError WinError 10022` twice while worker
processes started on Windows; the first run's log has none, so it does not explain that reset.
