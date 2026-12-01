# Read replica

Phase D8. A replica is a second PostgreSQL server that follows the main one and answers questions
only. **Rehearsed on one development computer. No real replica exists.** You do not need one at
launch: add it when reports slow the shop down.

## What reads where

| Reads the replica (when it may) | Why that is safe |
| --- | --- |
| `GET /admin/reports/summary`, `orders.csv`, `ledger.csv` | A report of a period. At most the lag limit old |
| `GET /admin/audit-logs` | A history list. Nobody changes rows from it |
| `GET /admin/sms-messages`, `.../summary` | A history list; rows are written by the worker |

**Everything else reads and writes the main database:** orders (a customer sees the order just
placed), money, payouts, stock, carts, logins, and every admin list somebody acts on and reloads
(orders, payouts, payments, shops, products, users, returns, reviews, prescriptions, tickets,
coupons, content). No write can reach the replica: it refuses writes.

Two things can be up to the lag limit old, and that is accepted:

- a payout marked paid a moment ago may be missing from a **ledger CSV** exported right after
  (the payouts page itself shows it at once);
- an action done a moment ago may not be in the **audit log** yet.

`tests/test_replica.py` fails when another page starts reading the replica. Before adding one to the
list: is it a `GET`, and may it be 30 seconds old for the person who just changed something?

Scripts: `db_audit` reads the replica (the structure is the same there). `db_monthly_report` uses
the main database when the read address is a real replica, because every server counts its own
queries.

## When reads go back to the main database

The application asks, at most every `DB_REPLICA_CHECK_SECONDS`, how far the replica is. Reads go to
the main database, with no error, when:

- it does not answer within `DB_REPLICA_TIMEOUT_SECONDS`;
- it has not applied everything and its last applied change is older than
  `DB_REPLICA_MAX_LAG_SECONDS` (30);
- it is not a standby and is not the main database itself (promoted, or a wrong address);
- it fails or cancels a query while answering a page: that query is asked again on the main
  database, and the rest of the page too.

A query stopped by its own time limit is **not** run a second time.

Limits of this:

- A replica can be up to the limit plus the check interval (35 s) behind before it is dropped.
- The lag is measured as the age of the last applied change. After a quiet time, the first new
  change can make a healthy replica look old for one check. That errs towards the main database.
- All reads falling back means the main database carries the reports too. Watch it.
- The first request after a replica dies may take the timeout (2 s) longer.

## Settings

| Setting | Default | |
| --- | --- | --- |
| `DATABASE_READ_URL` | empty | The replica, with the read only role. Empty: no replica |
| `DB_REPLICA_MAX_LAG_SECONDS` | 30 | |
| `DB_REPLICA_CHECK_SECONDS` | 5 | |
| `DB_REPLICA_TIMEOUT_SECONDS` | 2 | Connecting and checking |

Each API process also opens a pool to the replica (`DB_POOL_SIZE` and `DB_MAX_OVERFLOW`): count it
against the **replica's** `max_connections`.

## Add a replica on the real server

**Managed database:** create a "read replica" in the provider's panel, in the same region. Copy its
address into `DATABASE_READ_URL` with the `freya_readonly` user and password (roles are copied from
the main database). Restart the API.

**Your own servers** (two machines, private network):

```
# main server, postgresql.conf (restart once)
wal_level = replica
max_wal_senders = 5
wal_keep_size = 2GB

# main server
psql -c "create role replicator with replication login password '...'"
# pg_hba.conf:  host replication replicator <replica address>/32 scram-sha-256
psql -c "select pg_reload_conf()"

# replica machine, empty data folder
pg_basebackup -h <main> -U replicator -D $PGDATA -R -X stream -c fast
pg_ctl -D $PGDATA start
psql -c "select pg_is_in_recovery()"        # t
```

`-R` writes the address of the main server into the replica's settings. Keep the password in
`~/.pgpass` of the database user. Use TLS if the network is not private. On the replica set
`max_standby_streaming_delay` (default 30 s): how long it waits for a running report before it
cancels it to catch up.

## Watch it

- `/metrics`: `freya_replica_usable` (0: reads are on the main database) and
  `freya_replica_lag_seconds`. Alert: usable 0 for 5 minutes.
- The log says `reads use the main database`, with the reason, when it changes.
- On the main server: `select application_name, state, replay_lag from pg_stat_replication;`
- Own servers: a replica that is off makes the main server keep change files only up to
  `wal_keep_size`; after longer, make the replica again. If you add a replication slot instead, watch
  the disk: an unused slot fills it.

## Switch it off

Empty `DATABASE_READ_URL` and restart the API. Everything reads the main database.

## Failover (not built)

If the main database dies, this application does **not** switch to the replica by itself. That
would need: a way to decide that the main server is really dead (and to keep it from coming back and
taking writes), `pg_ctl promote` on the replica, pointing `DATABASE_URL` and
`DATABASE_MIGRATE_URL` at it, restarting everything, accepting the loss of the changes not yet
copied, and building a new replica. A managed database with "high availability" does this for you;
that is a different product from a read replica. Until then: restore ([db-recovery.md](db-recovery.md)).

## Rehearsal

```
uv run python -m scripts.replica_rehearsal      # throwaway clusters on 5546 and 5547, about 3 min
```

Measured 2026-12-01, one Windows computer, both servers on it, so network delay is not included:

| What | Measured |
| --- | --- |
| `pg_basebackup -R` of a fresh database | 7.3 s |
| 10,000 rows in one transaction (written in 0.17 s): replica complete after the commit | 0.045 s |
| 10,000 rows in 100 transactions: replica behind after each commit | median 14 ms, most 15 ms (about the smallest step the clock there can measure) |
| Replica held back past the 30 s limit | refused at 34.5 s; every page answered from the main database |
| Replica stopped during a running read | answered by the main database |
| Replica stopped for 60 s | 138 requests, **0 failed**; median 6.6 ms, slowest 2.0 s |
| Replica started again | complete after 2.4 s, used again after 3.0 s |
