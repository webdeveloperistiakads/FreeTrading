# Monthly partitions and archiving

Phase D9. **Built and proven on one development computer.** No real server has run it, and no real
archive storage exists. Run the commands in the `backend` folder.

A partitioned table is one table to the application, stored as one piece for each month. Old months
can be removed at once, and a question about recent rows reads recent months only.

## Which tables

| Table | Kept (whole months before this one) | Setting |
| --- | ---: | --- |
| `audit_logs` | 24 | `PARTITION_KEEP_MONTHS_AUDIT_LOGS` |
| `sms_messages` | 12 | `PARTITION_KEEP_MONTHS_SMS` |
| `webhooks_inbox` | 6 | `PARTITION_KEEP_MONTHS_WEBHOOKS` |
| `order_status_events` | 36 | `PARTITION_KEEP_MONTHS_EVENTS` |
| `shipment_events` | 36 | `PARTITION_KEEP_MONTHS_EVENTS` |

All five are split by `created_at`, by calendar month in **UTC** (a month starts at 06:00 on the 1st
in Dhaka). Names: `audit_logs_y2027m03`, and `audit_logs_default`.

They are still small ([db-performance.md](db-performance.md) puts the point where it matters at
millions of rows). They are split now because doing it later, on large live tables, is harder.

## Not partitioned, and why

| Table | Why |
| --- | --- |
| `seller_ledger_entries` (the money ledger) | Its unique `ref` stops one cause being booked twice. PostgreSQL requires the partition column in every unique index, so splitting by month would let the same sale be booked again in another month. It is never removed either |
| `stock_movements` | No retention rule was given: it is business history. Far below the size where it matters. It can be added later the same way |
| `orders`, `payments`, `invoices` and the rest | Other tables point at them, and they are not logs |

No foreign key points **at** any of the five split tables. `order_status_events` and
`shipment_events` point at `seller_orders` and `shipments`; those keys still hold
(`ON DELETE RESTRICT`).

## What changed in the rules

- The primary key is `(id, created_at)`. `id` is still a random UUID and the application still finds
  a row by `id` alone.
- **One webhook once.** The unique index on `(provider, event_id)` could not stay. A new table
  `webhook_event_keys` holds the pair, unique; a trigger fills it before every insert, so the
  database still refuses a repeat from anybody, in any month. It is never archived: a message sent
  again after its month was removed is still refused.
- **One SMS row for one id** (the sending task's id): a trigger refuses a second one.
- `db_audit` checks a split table once, and allows the partition column in its key.
- `webhook_event_keys` grows for ever, about 170 bytes an event here (68 MB for 400,000).

## Making new months

The timed job `maintenance.partitions` (Celery beat, every day 00:45) makes this month and the next
3 where they are missing. It uses the database function `freya_create_partition`, which does only
that: the application role still cannot create or change tables.

A **default partition** takes any row no month claims, so **an insert never fails** because a month
is missing. When the month is made later, its rows move into it. The function refuses months more
than a year away from today; such rows stay in the default partition.

Alert: `freya_partitions_missing` in `/metrics` above 0 ([monitoring](../backend/docs/monitoring.md)).
With 3 months made ahead, that leaves weeks to repair it.

```
uv run python -m scripts.db_partitions status
uv run python -m scripts.db_partitions create --dry-run
uv run python -m scripts.db_partitions create
```

Making a month locks the default partition, and for the two event tables briefly blocks writes to
`seller_orders` or `shipments`. It gives up after 3 seconds and tries again the next day.

## Archiving old months

```
uv run python -m scripts.db_partitions archive --dry-run    # what would happen
uv run python -m scripts.db_partitions archive
```

For each month older than its table keeps: **detach** it, **write** it to
`PARTITION_ARCHIVE_DIR/<table>/<month>_<time>.csv.gz` with a `.sha256` and a `.json` manifest,
**check** the file (checksum, then load it again and compare every row both ways), and only then
**drop** it. If anything fails, the detached month stays in the database and the next run takes it up.

Left alone: a webhook month with messages never processed, and any table whose copy from the
migration is still there.

- **Needs the owner of the tables** (`DATABASE_MIGRATE_URL`).
- **Off by default in the timed job.** Run the command yourself (monthly), or set
  `PARTITION_AUTO_ARCHIVE=true` on a worker that has the owner's address.
- **The files are then the only copy** (older backups also hold the rows, until retention removes
  them). They hold phone numbers. Copy them to private storage elsewhere and keep the folder safe.
- To look into an archived month:
  `uv run python -m scripts.db_partitions restore <manifest.json>` loads it into a new table
  `restored_<month>`, beside the others. Drop it afterwards.
- An old order loses its status history on its page once those months are archived (after 36).

## Moving an existing database (migrations 0020 to 0024)

1. Take a backup ([db-recovery.md](db-recovery.md)). Check free disk: about **twice the size of the
   five tables** until the old copies are dropped.
2. Do it at a quiet time, best with the shop closed for a few minutes. `uv run alembic upgrade head`.
   Each table is copied while it stays in use; then it is **locked for the final comparison** and
   swapped. Here writes waited up to 6 s for the lock per table (one writer saw 8.8 s once). The
   application gives up waiting after 5 s and answers "busy", so on a busy shop some requests would
   fail during those moments.
3. If it stops half way (a lock not obtained within 5 s), run it again.
4. **Deploy the new code together with the migration, and not one without the other.** The new
   code expects the new webhook tables, and the older code no longer accepts a webhook after the
   migration: `deploy.sh rollback` alone is not safe here. On a server that is already live, close
   webhooks and the shop for this one release.
5. Check, then drop the old copies:

```
uv run python -m scripts.db_partitions old            # every old row must be in the new table
uv run python -m scripts.db_partitions old --drop
uv run python -m scripts.db_audit
```

Run step 5 soon: later changes are only in the new tables, so the copies grow stale.

**Going back** (`alembic downgrade 0019`) rebuilds plain tables from what the partitioned ones hold
now. Months already archived do not come back by themselves.

## Measured on a development computer

2026-12-01, one Windows computer, PostgreSQL 16, medium data (database 2.1 GB): 500,000 audit rows,
100,000 texts, 400,000 webhooks, 1.1 million order events, 400,000 shipment events.

| What | Measured |
| --- | --- |
| Migrations 0020 to 0024, forward | 71 to 87 s (three runs) |
| Backward to 0019 | 45 s |
| Table locked at the swap | 0.4 s (texts) to 5.7 s (webhooks) |
| With a writer inserting and updating the whole time | 536 transactions, no errors, **nothing lost**; slowest 8.8 s, 4 over 1 s |
| Data after going back and forward again | identical (row counts and a checksum of every row) |
| Archive 6 old webhook months, 199,170 rows, checked and dropped | 11 s, 8 MB of files |
| Remove a month of 93,404 events: `DELETE` against detach and drop | 78 ms against **14 ms** (and `DELETE` leaves the space to vacuum) |
| 200 orders at once with payouts and refunds on the split tables | all 10 checks passed, 0 deadlocks, 100 sales |

The 200-order run took 167 s, nearly all in 5 payout runs booking 9,300 parcels at once. The split
tables took about 0.1 s of the database's time in it.

### Which months a question reads (`EXPLAIN ANALYZE`)

"Newest" includes the 3 empty future months and the default partition.

| Question | Partitions read, of 17 |
| --- | --- |
| Audit log of the last 7 days | 6: November, December, 3 future, default |
| SMS alert, last 15 minutes | 5: December, 3 future, default |
| History of a recent parcel; events of a new shipment | 6 |
| History of the oldest parcel | 17 (it is a year old) |
| Newest audit rows **with no date filter** | **17** |
| One text or webhook **by its id** | **17** |

The last two read every month's index: 0.4 ms and 3.9 ms here, and it grows with the number of
months. If it ever matters, give the admin pages a date filter by default.

## Still to do on the real server

- Run the migrations there (nothing is live yet, so they are instant).
- Choose private archive storage, schedule the archive command, copy the files off the server.
- Set the alert on `freya_partitions_missing`.
- Confirm the retention periods with the owner and a lawyer.
- Look again at real size.
