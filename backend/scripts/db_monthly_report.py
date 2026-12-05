"""The monthly look at the database (docs/monitoring.md). Reads only; prints the report.

    uv run python -m scripts.db_monthly_report
    uv run python -m scripts.db_monthly_report --save month.json --previous last-month.json
    uv run python -m scripts.db_monthly_report --url postgresql://...

It connects with DATABASE_READ_URL, else DATABASE_URL, and every transaction is read only. The
only thing it can write is the file named by --save (table sizes, to compare next month). When
DATABASE_READ_URL is a real replica it uses DATABASE_URL instead: a replica counts only its own
queries and index uses, and the report is about the main database.

The slow query list needs the pg_stat_statements extension and, to see the queries of other
database users, the pg_read_all_stats role. Run it as the read only role (docs/db-setup.md).
Counts such as "never used" are since the statistics were last reset: the report says when.

Phase: D10
"""

import argparse
import asyncio
import json
import sys
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import asyncpg

from app.core.config import get_settings
from app.core.logging import scrub_text

TOP = 10
STATEMENT_MS = "60000"
BLOAT_MIN_BYTES = 8 * 1024 * 1024  # smaller indexes are not worth rebuilding
BLOAT_SHARE = 0.4

# Only data statements: the text of others (CREATE ROLE ... PASSWORD) can hold a literal secret.
SLOW_QUERIES = """
    SELECT calls, mean_exec_time AS mean_ms, total_exec_time AS total_ms, rows, query
    FROM pg_stat_statements
    WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
      AND query ~* '^\\s*(select|insert|update|delete|with)\\M'
    ORDER BY total_exec_time DESC LIMIT $1"""

# A table split into partitions is reported once: its indexes and sizes are the sums.
UNUSED_INDEXES = """
    SELECT t.relname AS table, i.relname AS index, sum(pg_relation_size(p.id))::bigint AS bytes
    FROM pg_index x
    JOIN pg_class i ON i.oid = x.indexrelid AND NOT i.relispartition
    JOIN pg_class t ON t.oid = x.indrelid
    JOIN pg_namespace n ON n.oid = t.relnamespace AND n.nspname = 'public'
    CROSS JOIN LATERAL (
        SELECT i.oid AS id UNION SELECT relid FROM pg_partition_tree(i.oid)
    ) p
    LEFT JOIN pg_stat_user_indexes s ON s.indexrelid = p.id
    WHERE NOT x.indisunique AND NOT x.indisprimary
    GROUP BY t.relname, i.relname
    HAVING coalesce(sum(s.idx_scan), 0) = 0
    ORDER BY bytes DESC, 1, 2"""

# An estimate: the pages a freshly built B-tree would need (90 percent full, from the planner's
# average column widths) beside the pages it has. Indexes on expressions and other kinds of index
# are left out. Check a suspect with the pgstattuple extension before rebuilding it.
BLOATED_INDEXES = """
    WITH wanted AS (
        SELECT t.relname AS table, i.relname AS index, i.relpages::bigint AS pages,
               i.reltuples AS tuples, sum(s.avg_width) AS width, count(*) AS columns,
               count(s.avg_width) AS known, x.indnatts AS all_columns
        FROM pg_index x
        JOIN pg_class i ON i.oid = x.indexrelid
        JOIN pg_class t ON t.oid = x.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace AND n.nspname = 'public'
        JOIN pg_am am ON am.oid = i.relam AND am.amname = 'btree'
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY (x.indkey)
        LEFT JOIN pg_stats s
          ON s.schemaname = n.nspname AND s.tablename = t.relname AND s.attname = a.attname
        WHERE x.indpred IS NULL AND x.indexprs IS NULL AND i.reltuples > 0
        GROUP BY t.relname, i.relname, i.relpages, i.reltuples, x.indnatts
    )
    SELECT "table", "index", pages * 8192 AS bytes,
           greatest(0, 1 - ceil(tuples * (width + 12) / (8192 * 0.9)) / pages) AS share
    FROM wanted
    WHERE known = all_columns AND pages * 8192 >= $1
    ORDER BY share DESC, bytes DESC"""

TABLES = """
    SELECT c.relname AS table, sum(pg_total_relation_size(p.id))::bigint AS bytes,
           coalesce(sum(greatest(part.reltuples, 0)) FILTER (WHERE part.relkind <> 'p'), 0)
               ::bigint AS rows,
           coalesce(sum(s.n_dead_tup), 0)::bigint AS dead_rows,
           max(s.last_autovacuum) AS last_autovacuum
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = 'public'
    CROSS JOIN LATERAL (
        SELECT c.oid AS id UNION SELECT relid FROM pg_partition_tree(c.oid)
    ) p
    JOIN pg_class part ON part.oid = p.id
    LEFT JOIN pg_stat_user_tables s ON s.relid = p.id
    WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition
    GROUP BY c.relname
    ORDER BY bytes DESC, 1"""

CAPACITY = """
    SELECT pg_database_size(current_database()) AS bytes,
           (SELECT sum(numbackends) FROM pg_stat_database) AS connections,
           current_setting('max_connections')::int AS max_connections,
           blks_hit::float8 / nullif(blks_hit + blks_read, 0) AS cache_hit,
           xact_commit + xact_rollback AS transactions, deadlocks, temp_bytes, stats_reset,
           extract(epoch FROM now() - coalesce(stats_reset, pg_postmaster_start_time()))
               AS seconds
    FROM pg_stat_database WHERE datname = current_database()"""

ORDERS = """
    SELECT count(*) FILTER (WHERE placed_at >= now() - interval '30 days') AS last_30,
           count(*) FILTER (WHERE placed_at < now() - interval '30 days') AS before
    FROM orders WHERE placed_at >= now() - interval '60 days'"""


def size(value: float) -> str:
    for unit in ("B", "kB", "MB", "GB"):
        if abs(value) < 1024:
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def table(headers: list[str], rows: list[list[str]]) -> list[str]:
    if not rows:
        return ["Nothing found."]
    return [
        "| " + " | ".join(headers) + " |",
        "|" + " --- |" * len(headers),
        *("| " + " | ".join(row) + " |" for row in rows),
    ]


def one_line(query: str) -> str:
    text = " ".join(query.split()).replace("|", "\\|")
    return scrub_text(text if len(text) <= 160 else text[:157] + "...")


async def slow_queries(conn: asyncpg.Connection) -> list[str]:
    rows = await conn.fetch(SLOW_QUERIES, TOP)
    return table(
        ["Total s", "Mean ms", "Calls", "Rows", "Query"],
        [
            [
                f"{r['total_ms'] / 1000:.1f}",
                f"{r['mean_ms']:.1f}",
                str(r["calls"]),
                str(r["rows"]),
                f"`{one_line(r['query'])}`",
            ]
            for r in rows
        ],
    )


async def unused_indexes(conn: asyncpg.Connection) -> list[str]:
    rows = await conn.fetch(UNUSED_INDEXES)
    return table(
        ["Table", "Index", "Size"],
        [[r["table"], r["index"], size(r["bytes"])] for r in rows],
    )


async def bloated_indexes(conn: asyncpg.Connection) -> list[str]:
    rows = await conn.fetch(BLOATED_INDEXES, BLOAT_MIN_BYTES)
    return table(
        ["Table", "Index", "Size", "Empty space (estimate)"],
        [
            [r["table"], r["index"], size(r["bytes"]), f"{float(r['share']):.0%}"]
            for r in rows
            if float(r["share"]) >= BLOAT_SHARE
        ],
    )


def table_growth(rows: list[Any], previous: dict[str, Any]) -> list[str]:
    before = previous.get("tables", {})
    lines = []
    for r in rows:
        old = before.get(r["table"])
        grown = "-" if old is None else f"{size(r['bytes'] - old['bytes'])}"
        more = "-" if old is None else f"{r['rows'] - old['rows']:+d}"
        vacuum = r["last_autovacuum"]
        lines.append(
            [
                r["table"],
                size(r["bytes"]),
                grown,
                str(r["rows"]),
                more,
                str(r["dead_rows"]),
                vacuum.date().isoformat() if vacuum else "never",
            ]
        )
    head = ["Table", "Size", "Size change", "Rows (about)", "Row change", "Dead rows", "Vacuumed"]
    note = (
        [f"Changes since {previous['taken']}."]
        if before
        else ["No earlier file given (--previous), so there is nothing to compare with."]
    )
    return [*note, "", *table(head, lines)]


async def capacity(conn: asyncpg.Connection) -> list[str]:
    r = await conn.fetchrow(CAPACITY)
    used = r["connections"] / r["max_connections"]
    hit = r["cache_hit"]
    reset = r["stats_reset"]
    rows = [
        ["Database size", size(r["bytes"]), "disk below 80 %"],
        [
            "Connections now",
            f"{r['connections']} of {r['max_connections']} ({used:.0%})",
            "below 70 %",
        ],
        ["Cache hit rate", "-" if hit is None else f"{hit:.2%}", "99 % or more"],
        [
            "Transactions per second (average)",
            f"{r['transactions'] / max(float(r['seconds']), 1):.1f}",
            "compare with last month",
        ],
        ["Deadlocks", str(r["deadlocks"]), "0"],
        ["Temporary files written", size(r["temp_bytes"]), "small"],
        [
            "Statistics counted since",
            reset.date().isoformat() if reset else "the server started",
            "-",
        ],
    ]
    return table(["Measure", "Value", "Wanted"], rows)


async def traffic(conn: asyncpg.Connection) -> list[str]:
    r = await conn.fetchrow(ORDERS)
    return table(
        ["Orders", "Number"],
        [["Last 30 days", str(r["last_30"])], ["The 30 days before", str(r["before"])]],
    )


async def report(url: str, previous: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
    """The report as text, and the figures to keep for next month."""
    conn = await asyncpg.connect(
        url.replace("+asyncpg", ""),
        server_settings={
            "default_transaction_read_only": "on",
            "statement_timeout": STATEMENT_MS,
        },
    )
    now = datetime.now(UTC).date().isoformat()
    kept: dict[str, Any] = {"taken": now, "tables": {}}
    try:
        database = await conn.fetchval("SELECT current_database()")

        async def tables(connection: asyncpg.Connection) -> list[str]:
            rows = await connection.fetch(TABLES)
            kept["tables"] = {r["table"]: {"bytes": r["bytes"], "rows": r["rows"]} for r in rows}
            return table_growth(rows, previous or {})

        sections: list[tuple[str, Callable[[asyncpg.Connection], Awaitable[list[str]]]]] = [
            (f"Top {TOP} queries by total time", slow_queries),
            ("Indexes never used", unused_indexes),
            ("Indexes that may be bloated", bloated_indexes),
            ("Table size and growth", tables),
            ("Capacity", capacity),
            ("Traffic", traffic),
        ]
        lines = [f"# Monthly database report: {database}, {now}", ""]
        for title, section in sections:
            lines += [f"## {title}", ""]
            try:
                lines += await section(conn)
            except asyncpg.PostgresError as exc:  # one missing right must not lose the rest
                lines.append(f"Not available: {type(exc).__name__}: {scrub_text(str(exc))}")
            lines.append("")
    finally:
        await conn.close()
    return "\n".join(lines), kept


async def report_url(read_url: str, primary_url: str) -> str:
    """The read address, unless it leads to a standby."""
    if not read_url:
        return primary_url
    try:
        conn = await asyncpg.connect(read_url.replace("+asyncpg", ""), timeout=5)
    except (OSError, asyncpg.PostgresError, TimeoutError):
        return primary_url
    try:
        standby = await conn.fetchval("SELECT pg_is_in_recovery()")
    finally:
        await conn.close()
    return primary_url if standby else read_url


def main() -> None:
    parser = argparse.ArgumentParser(description="Monthly database report (read only).")
    parser.add_argument("--url", default="")
    parser.add_argument("--save", type=Path, help="keep table sizes for next month")
    parser.add_argument("--previous", type=Path, help="a file kept with --save")
    args = parser.parse_args()
    settings = get_settings()
    url = args.url or asyncio.run(report_url(settings.DATABASE_READ_URL, settings.DATABASE_URL))
    previous = json.loads(args.previous.read_text(encoding="utf-8")) if args.previous else None
    text, kept = asyncio.run(report(url, previous))
    # a Windows console may not know every character of a query
    sys.stdout.reconfigure(errors="replace")  # type: ignore[union-attr]
    print(text)
    if args.save:
        args.save.write_text(json.dumps(kept, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
