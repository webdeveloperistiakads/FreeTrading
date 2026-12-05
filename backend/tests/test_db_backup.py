"""Backups and the restore drill: the manifest, the comparison, the retention rule and the refusal
to restore into anything not named "restore". The last test makes a real backup of the test
database and restores it; it needs pg_dump and an account that may create databases.

Phase: D4
"""

import json
import tempfile
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import asyncpg
import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine

from conftest import _test_url
from scripts import local_pg
from scripts.db_backup import STAMP, backup, backups, checksum, keep, prune, source_url
from scripts.db_restore_drill import check_target, compare, drill, drop
from scripts.env_file import read_values
from scripts.pg_cluster import Cluster, conf_value, make_folder, remove_folder


@pytest.fixture
def folder() -> Iterator[Path]:
    # not pytest's tmp_path: its shared folder is not always readable on Windows
    with tempfile.TemporaryDirectory() as made:
        yield Path(made)


def manifest(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "tables": {"orders": 10, "payouts": 2},
        "money": {"ledger_poisha": 500, "payouts_poisha": 300},
        "revision": "0019",
    }
    return {**base, **changes}


def test_an_equal_restore_has_no_problems() -> None:
    assert compare(manifest(), manifest()) == []


@pytest.mark.parametrize(
    ("restored", "said"),
    [
        (manifest(tables={"orders": 10}), "table missing: payouts"),
        (manifest(tables={"orders": 10, "payouts": 2, "extra": 0}), "table not in the manifest"),
        (manifest(tables={"orders": 9, "payouts": 2}), "rows of orders: 9 restored, 10"),
        (manifest(money={"ledger_poisha": 499, "payouts_poisha": 300}), "money ledger_poisha: 499"),
        (manifest(money={"payouts_poisha": 300}), "money ledger_poisha: None"),
        (manifest(revision="0018"), "migration: 0018 restored"),
    ],
)
def test_every_difference_is_named(restored: dict[str, Any], said: str) -> None:
    problems = compare(manifest(), restored)
    assert len(problems) == 1 and said in problems[0], problems


@pytest.mark.parametrize("name", ["freya", "freya_test", "freya_scale", "postgres", ""])
def test_only_a_database_named_restore_is_written_to(name: str) -> None:
    with pytest.raises(SystemExit, match="Refusing"):
        check_target(name)


async def test_the_drill_and_the_drop_refuse_before_they_connect(folder: Path) -> None:
    nowhere = make_url("postgresql://nobody:x@127.0.0.1:1/postgres")
    with pytest.raises(SystemExit, match="Refusing"):
        await drill(folder / "missing.json", nowhere, "freya")
    with pytest.raises(SystemExit, match="Refusing"):
        await drop(nowhere, "freya")


def at(days_ago: int, hour: int = 2) -> datetime:
    return datetime(2026, 12, 1, hour, tzinfo=UTC) - timedelta(days=days_ago)


def test_retention_keeps_daily_weekly_and_monthly() -> None:
    taken = [at(days) for days in range(120)]
    kept = keep(taken, daily=7, weekly=4, monthly=3)
    assert {at(days) for days in range(7)} <= kept
    # 2026-12-01 is a Tuesday: the Sundays before it end the three earlier weeks
    assert {at(2), at(9), at(16)} <= kept
    # the newest of November and of October
    assert {at(1), at(31)} <= kept
    assert len(kept) == 7 + 2 + 1, sorted(kept)


def test_retention_keeps_one_a_day_and_never_drops_the_newest() -> None:
    morning, evening = at(0, 2), at(0, 20)
    assert keep([morning, evening], daily=7, weekly=0, monthly=0) == {evening}
    assert keep([at(400)], daily=1, weekly=0, monthly=0) == {at(400)}
    # days without a backup do not count: seven backups, however far apart, all stay
    sparse = [at(days * 40) for days in range(7)]
    assert keep(sparse, daily=7, weekly=0, monthly=0) == set(sparse)


def _fake_backup(folder: Path, database: str, taken: datetime) -> None:
    stem = f"{database}_{taken.strftime(STAMP)}"
    for suffix in (".dump", ".dump.sha256", ".manifest.json"):
        (folder / f"{stem}{suffix}").write_text("x")


def test_pruning_removes_whole_backups_of_that_database_only(folder: Path) -> None:
    for days in range(10):
        _fake_backup(folder, "freya", at(days))
    _fake_backup(folder, "freya_scale", at(300))
    _fake_backup(folder, "freya_scale", at(301))
    (folder / "freya_20200101T000000Z.dump.part").write_text("unfinished")
    removed = prune(folder, "freya", daily=3, weekly=0, monthly=0)
    assert len(removed) == 7
    assert [taken for taken, _ in backups(folder, "freya")] == [at(2), at(1), at(0)]
    assert len(backups(folder, "freya_scale")) == 2
    assert len(list(folder.glob("freya_2026*"))) == 3 * 3
    assert (folder / "freya_20200101T000000Z.dump.part").exists()


def test_a_dump_without_a_manifest_is_not_a_backup(folder: Path) -> None:
    (folder / "freya_20261201T000000Z.dump").write_text("x")
    assert backups(folder, "freya") == []


def test_a_rehearsal_folder_is_removed_only_when_it_made_it(folder: Path) -> None:
    mine = make_folder(folder / "mine")
    remove_folder(mine)
    assert not mine.exists()
    (folder / "other").mkdir()
    (folder / "other" / "keep").write_text("x")
    with pytest.raises(SystemExit, match="Refusing"):
        remove_folder(folder / "other")
    assert (folder / "other" / "keep").exists()
    with pytest.raises(SystemExit, match="development database"):
        make_folder(local_pg.data_dir())


@pytest.mark.parametrize("port", [5432, 5544])
def test_a_rehearsal_cluster_never_uses_a_kept_port(folder: Path, port: int) -> None:
    with pytest.raises(SystemExit, match="Refusing"):
        Cluster(folder / "data", port)


def test_windows_paths_survive_postgresql_conf() -> None:
    assert conf_value('copy "%p" "C:\\a\\%f" it\'s') == "'copy \"%p\" \"C:\\\\a\\\\%f\" it''s'"


async def test_a_real_backup_restores_and_a_damaged_one_fails(
    db_engine: AsyncEngine, folder: Path
) -> None:
    admin_text = read_values().get("LOCAL_PG_SUPERUSER_URL", "") or _test_url()
    admin = make_url(admin_text).set(drivername="postgresql")
    try:
        local_pg.tool("pg_dump")
        conn = await asyncpg.connect(admin.render_as_string(hide_password=False), timeout=3)
    except (SystemExit, OSError, asyncpg.PostgresError, TimeoutError) as exc:
        pytest.skip(f"no pg_dump or no administrator: {exc}")
    try:
        may = await conn.fetchval(
            "SELECT rolcreatedb OR rolsuper FROM pg_roles WHERE rolname = current_user"
        )
    finally:
        await conn.close()
    if not may:
        pytest.skip("the account may not create a database")
    url = source_url(_test_url())
    path, made = await backup(url, folder)
    assert path.exists() and made["bytes"] > 0 and len(made["tables"]) > 50
    assert made["money"]["ledger_poisha"] == 0
    assert url.password and url.password not in path.read_text()
    target = "freya_test_restore_drill"
    await drop(admin, target)
    try:
        result = await drill(path, admin, target)
        assert result["passed"], result["problems"]
        with pytest.raises(SystemExit, match="already exists"):
            await drill(path, admin, target)
        await drop(admin, target)
        # a manifest that says more rows than the dump holds
        wrong = json.loads(path.read_text())
        wrong["tables"]["users"] += 1
        path.write_text(json.dumps(wrong))
        result = await drill(path, admin, target)
        assert not result["passed"] and "rows of users" in result["problems"][0]
        await drop(admin, target)
        dump = folder / made["file"]
        dump.write_bytes(dump.read_bytes()[:-10])
        assert checksum(dump) != made["sha256"]
        result = await drill(path, admin, target)
        assert not result["passed"] and "checksum" in result["problems"][0]
    finally:
        await drop(admin, target)
