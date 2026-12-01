# Backup and recovery

Phase D4. **Everything here was proven on one development computer, on throwaway databases. No real
server has a backup yet.** Run the commands in the `backend` folder.

## On a bad day

Bad day: data is gone or wrong (a bad release, a mistake by hand, a broken disk, a break-in).

| Who | Does |
| --- | --- |
| Whoever notices | Calls the **on call developer** and the **owner** |
| Developer | Stops the damage, finds the time it happened, restores into a **new** database, checks it |
| **Owner** | **Decides** whether to switch to the restored database, knowing what will be lost |
| Support lead | Tells customers. Finance checks payments and payouts afterwards |

1. **Stop writing.** Stop `beat` and the worker, then the API (the website shows its maintenance
   page). Every minute of orders after the damage is a minute that a restore throws away.
2. **Write down the time** just before the damage: from the logs, the audit log, the release time.
   Say the time zone.
3. **Keep the damaged database.** Do not delete or overwrite it. Take a backup of it too
   (`uv run python -m scripts.db_backup --no-prune`).
4. **Restore into a new database.** Point in time if you have it (loses least), else the newest
   backup.
5. **Check it:** rows of the important tables, the money sums, the newest order. For a backup,
   `scripts.db_restore_drill` does this.
6. **Owner decides.** Then point `DATABASE_URL`, `DATABASE_MIGRATE_URL` (and `DATABASE_READ_URL`)
   at the restored database, run `uv run alembic current` (it must show the newest revision, else
   `upgrade head`), start the API, worker and beat, and place a test order.
7. **Repair the gap.** Orders and payments after the restore point are not in the database. Find
   them in the SMS provider's log, the courier panels and the payment company's statements.
8. Afterwards write down what happened and how long each step took.

## Managed database (the planned production setup)

The provider makes the base backups and keeps the change log (WAL) itself. You do not run
`pg_basebackup` or an archive command.

- Switch on **point in time recovery** and keep at least 30 days.
- A restore is a button or one command: choose the time, and the provider builds a **new** database
  server with the data as it was then. The old one stays. Then continue at step 5.
- Ask the provider, and write the answers here: how far back, how much can be lost (usually minutes
  or less), how long a restore of your size takes.
- Still run `scripts.db_backup` every night to storage **outside** that provider, and the restore
  drill every month. A deleted account or a billing mistake takes the provider's backups with it.

## The logical backup (any server)

```
uv run python -m scripts.db_backup                  # one backup of the database in .env
uv run python -m scripts.db_restore_drill           # restore the newest one and compare
```

- Files: `<database>_<UTC time>.dump` (pg_dump custom format), `.sha256`, `.manifest.json` (size,
  rows of every table, ledger and payout sums, migration). Dump and manifest show the same moment.
- Settings in `.env`: `BACKUP_DATABASE_URL` (empty: the migration role; a read only account is
  enough), `BACKUP_DIR`, `BACKUP_KEEP_DAILY=7`, `BACKUP_KEEP_WEEKLY=4`, `BACKUP_KEEP_MONTHLY=3`,
  `RESTORE_ADMIN_URL` (an account that may create databases; drill only). Passwords are never
  printed and never on a command line.
- Retention removes old backups of the same database after a successful one.
- The drill makes a database with "restore" in its name, refuses every other name and any database
  that exists, prints **PASS** or **FAIL**, exits 0 or 1, and removes what it made after a PASS.
- A backup holds phone numbers and addresses. Keep the folder private, copy it to another machine,
  and encrypt what leaves the server ([hosting-guide.md](hosting-guide.md), step 15).
- Roles are not inside a dump. On a new server run `scripts.db_roles` after restoring, then check
  that the app cannot change the ledger.

Schedule it, for example with cron:

```
15 2 * * *  cd /opt/freya/backend && uv run python -m scripts.db_backup      >> /var/log/freya-backup.log 2>&1
0  4 1 * *  cd /opt/freya/backend && uv run python -m scripts.db_restore_drill >> /var/log/freya-drill.log 2>&1
```

Make a failed run (exit code not 0) send an alert. On Windows use Task Scheduler with the same
commands.

To restore by hand:

```
createdb -h HOST -U USER freya_restored
pg_restore -h HOST -U USER -d freya_restored --no-owner --no-privileges --exit-on-error <file>.dump
```

## Point in time recovery on your own server

Only for a database you run yourself. `scripts/pitr_rehearsal.py` runs exactly these steps on a
throwaway cluster on port 5546.

**Before the bad day**, in `postgresql.conf` (restart once):

```
wal_level = replica
archive_mode = on
# Linux; the folder must be on ANOTHER machine or storage
archive_command = 'test ! -f /archive/wal/%f && cp %p /archive/wal/%f'
# Windows
# archive_command = 'if not exist "D:\\wal\\%f" (copy "%p" "D:\\wal\\%f" >nul) else (exit 1)'
archive_timeout = 60
```

A base backup every night, also kept elsewhere:

```
pg_basebackup -h HOST -U REPLICATION_USER -D /archive/base/2027-01-15 -X stream -c fast
```

Watch `pg_stat_archiver`: `failed_count` must not grow, and `last_archived_time` must be recent. A
full disk or a failing archive command silently ends your protection and fills the server's disk.

**On the day:**

```
pg_ctl -D $PGDATA -m fast stop
mv $PGDATA $PGDATA.damaged                       # keep it
cp -a /archive/base/<newest before the damage> $PGDATA
chmod 700 $PGDATA
cat >> $PGDATA/postgresql.auto.conf <<'EOF'
restore_command = 'cp /archive/wal/%f %p'
recovery_target_time = '2027-01-15 14:03:00+06'  # just before the damage
recovery_target_inclusive = off
recovery_target_action = 'promote'
EOF
touch $PGDATA/recovery.signal
pg_ctl -D $PGDATA -l recovery.log start
psql -c "select pg_is_in_recovery()"             # wait until it says f
```

**Then clear the recovery settings, every time:**

```
psql -c "alter system reset restore_command"
psql -c "alter system reset recovery_target_time"
psql -c "alter system reset recovery_target_inclusive"
psql -c "alter system reset recovery_target_action"
psql -c "select pg_reload_conf()"
```

Left in place, they are copied into the next base backup, and the next restore stops at the old
time. The first run of the rehearsal did exactly that and recovered none of the new rows. Take a new
base backup as soon as the database is checked.

If the disk is lost (no chosen time), do the same without the three `recovery_target_*` lines: the
database replays everything the archive has.

## Measured on a development computer

2026-12-01, one Windows computer, PostgreSQL 16. Medium data: 4.47 million rows, 1.4 GB base backup.
**A real server will give other numbers.** These are proposals until measured there.

| What | Development database | Medium data |
| --- | --- | --- |
| Logical backup, size | 0.44 MB | 305 MB |
| Logical backup, time | 1.3 s | 32.9 s |
| Restore into a new database | 4.9 s | 96.2 s |
| Whole drill (restore and compare) | 6.6 s | 97.9 s |
| Tables and rows compared | 60 and 2,775 | 61 and 4,469,137 |

| Point in time recovery (medium data) | Measured |
| --- | --- |
| Base backup (`pg_basebackup`) | 1.42 GB in 12.7 s |
| Damage undone: stop, copy back, replay to the chosen moment | 10.1 s, every table and money sum equal |
| Disk lost: restore from base backup and archive | 16.8 s |
| Data lost with the disk, `archive_timeout = 60` | 44 seconds of rows (44 of 100, one a second) |

### Proposed targets

| Situation | Data that can be lost | Time to be back (database only) |
| --- | --- | --- |
| Only a nightly logical backup | Up to **24 hours** | Minutes: 98 s here at medium size |
| WAL archive, chosen moment | Nothing before that moment; **everything after it** | Minutes |
| WAL archive, disk lost | Up to **60 seconds** (`archive_timeout`) plus any WAL not yet copied | Minutes |
| Managed provider | Its promise: ask | Its promise: ask |

Not in these times: noticing the problem, deciding, replaying a whole day of changes (here only
seconds of changes were replayed), switching the application over, and repairing the gap. Plan for
**hours** until the shop is open again.

## Still to do on the real server

- Switch on the provider's point in time recovery and do one restore to a chosen time.
- Schedule the nightly backup to storage elsewhere, with an alert when it fails or is 26 hours old.
- Run the drill there and write its numbers here.
