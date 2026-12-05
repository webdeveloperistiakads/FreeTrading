# Database setup

PostgreSQL 16. This page is for your own computer, with notes for a real server at the end. Run the
commands in the `backend` folder.

## Which database runs where

Docker is not installed on this computer, so there is no database container. There is a PostgreSQL 16
already installed (port 5432); it holds other projects and its account for this project may not
create roles or change server settings, so it is left alone. The project uses a **second, private
PostgreSQL 16** made from the same installed program:

| | |
|---|---|
| Port | `5544` |
| Data folder | `%LOCALAPPDATA%\freya-pg16` (change with `LOCAL_PG_DIR`) |
| Program folder | `C:\Program Files\PostgreSQL\16\bin` (change with `PG_BIN`) |
| Settings | `freya.conf` in the data folder, written by `scripts/local_pg.py` |

## 1. Start the database

```
uv run python -m scripts.local_pg init      # once
uv run python -m scripts.local_pg start     # after every restart of the computer
uv run python -m scripts.local_pg status
```

`init` writes `LOCAL_PG_SUPERUSER_URL` into `backend/.env`. `.env` is never committed.

## 2. Create the roles

```
uv run python -m scripts.db_roles
```

| Role | Setting in `.env` | May |
|---|---|---|
| `freya_owner` | `DATABASE_MIGRATE_URL` | Own the tables. Used by migrations only. Locally it may also create the test database |
| `freya_app` | `DATABASE_URL` | Read and write rows. It cannot create, change, empty or drop a table, and cannot change or delete the money ledger. The API and the workers use it |
| `freya_readonly` | `DATABASE_READ_URL` (optional) | Read only: reports, a future replica |

The script makes the passwords, writes the three addresses into `.env` and prints none of them. Run it
again at any time; it repairs missing rights.

## 3. Create the tables

```
uv run alembic upgrade head                       # connects as the owner
uv run python -m scripts.import_locations         # districts and areas
uv run python -m scripts.seed                     # demo data, optional
```

To keep the data you had on port 5432, copy it once into the empty new database before the migrations
(reads the old one only; replace `PASSWORD` with that database's password):

```
pg_dump -h localhost -p 5432 -U freya -Fc --no-owner --no-privileges --no-comments -f dev.dump freya
pg_restore -h localhost -p 5544 -U postgres -d freya --no-owner --no-privileges --no-comments --role=freya_owner dev.dump
uv run python -m scripts.db_roles
```

Delete `dev.dump` afterwards: it holds phone numbers. To go back to the old database, remove the
`DATABASE_*` lines from `.env`.

## 4. Check it

```
uv run python -m scripts.local_pg status
psql "postgresql://postgres@localhost:5544/freya" -c "select extname, extversion from pg_extension order by 1"
psql "postgresql://postgres@localhost:5544/freya" -c "show shared_preload_libraries" -c "show log_min_duration_statement" -c "show track_io_timing"
```

Expected: `citext`, `pg_stat_statements`, `pg_trgm`, `pgcrypto`, `plpgsql`; the libraries
`pg_stat_statements,auto_explain`; `200ms`; `on`.

The slowest queries since the last start:

```
select calls, round(mean_exec_time::numeric, 1) as ms, left(query, 120) from pg_stat_statements order by total_exec_time desc limit 20;
```

## The same settings for any other PostgreSQL 16

Add to `postgresql.conf` (or the provider's settings page) and restart:

```
shared_preload_libraries = 'pg_stat_statements,auto_explain'
pg_stat_statements.track = top
track_io_timing = on
log_min_duration_statement = 200ms
log_parameter_max_length = 0              # never log the values: they hold phone numbers
log_parameter_max_length_on_error = 0
# development only
auto_explain.log_min_duration = 200ms
auto_explain.log_parameter_max_length = 0
```

On production leave `auto_explain` out. The Docker compose files of the project are unchanged and have
never been run.

## Safety limits

Set by the application on every connection (`app/core/db_limits.py`):

| Setting | Default | Longer only for |
|---|---|---|
| `DB_STATEMENT_TIMEOUT_MS` | 30 s | The named jobs (payouts, daily money job, reconciliation, search rebuild, shop numbers, cleanups, report exports): `DB_JOB_STATEMENT_TIMEOUT_MS`, 5 minutes |
| `DB_IDLE_IN_TRANSACTION_TIMEOUT_MS` | 15 s | A transaction waiting for an outside service (courier, payment company, PDF, storage): `DB_OUTSIDE_WAIT_TIMEOUT_MS`, 2 minutes |
| `DB_LOCK_TIMEOUT_MS` | 5 s | Nothing |

A query stopped by a limit, or a deadlock, answers `503 database_busy` with `Retry-After`.
Migrations connect as the owner with no limits.

## Tests

`uv run pytest` builds `freya_test` as the owner. The role tests make their own throwaway roles and
database, and are skipped where no superuser is available.

## A real server (later)

- Create the three roles with `scripts/db_roles.py --admin-url ... --allow-remote --no-write-env`
  after putting the addresses with your chosen passwords into `.env`, or by hand with the same
  grants. Give the owner no `CREATEDB`.
- Put `DATABASE_MIGRATE_URL` only where migrations run.
- With one role only (nothing changes): leave `DATABASE_MIGRATE_URL` empty.
