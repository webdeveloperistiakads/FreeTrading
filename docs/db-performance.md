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
   Redis unreachable, because queuing a task retried over and over. It now takes about **1.5 s**
   (connection refused or silent server): task results are ignored, publishing has one try with
   short timeouts, the app's Redis client stops trying for 5 s after a failure, and a task that
   cannot be queued is kept in `deferred_tasks` and queued later by the beat job
   (`backend/tests/test_redis_outage.py`). Remaining: logins and login codes still need Redis.

Also: (6) search must use Meilisearch in production; the stand-in needed about 16 s to fill and
2.7 s per search with 50,000 products, and blocks the API process while it works. Meilisearch
itself was not measured.
