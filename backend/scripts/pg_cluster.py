"""Throwaway PostgreSQL clusters for rehearsals (restore, point in time recovery, replica).

A cluster lives in its own folder under %LOCALAPPDATA%\\freya-rehearsal (or REHEARSAL_DIR). A folder
is only ever removed when this module made it (it holds a marker file). The ports of the installed
PostgreSQL (5432) and of the development database (5544) are refused.

Phase: D4, D8
"""

import asyncio
import os
import secrets
import shutil
import socket
import subprocess  # nosec B404
import time
from pathlib import Path
from typing import Any

import asyncpg

from scripts import local_pg

MARKER = ".freya-rehearsal"
FORBIDDEN_PORTS = (5432, local_pg.PORT)


def rehearsal_root() -> Path:
    given = os.environ.get("REHEARSAL_DIR")
    if given:
        return Path(given)
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "freya-rehearsal"


def port_is_free(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) != 0


def remove_folder(folder: Path) -> None:
    """Delete a rehearsal folder. Refuses a folder this module did not make."""
    if not folder.exists():
        return
    if not (folder / MARKER).exists():
        raise SystemExit(f"Refusing to delete {folder}: it was not made by a rehearsal.")
    shutil.rmtree(folder)


def make_folder(folder: Path) -> Path:
    """An empty rehearsal folder (an older rehearsal in it is removed first)."""
    if folder.resolve() == local_pg.data_dir().resolve():
        raise SystemExit("Refusing: that is the development database.")
    remove_folder(folder)
    folder.mkdir(parents=True)
    (folder / MARKER).write_text("made by a rehearsal script; safe to delete\n", encoding="utf-8")
    return folder


def conf_value(text: str) -> str:
    """A quoted value for postgresql.conf, where a backslash starts an escape."""
    return "'" + text.replace("\\", "\\\\").replace("'", "''") + "'"


class Cluster:
    def __init__(self, data: Path, port: int, password: str = "") -> None:
        if port in FORBIDDEN_PORTS:
            raise SystemExit(f"Refusing port {port}: it belongs to a database that is kept.")
        self.data = data
        self.port = port
        self.password = password or secrets.token_hex(24)
        self.log = data.parent / f"{data.name}.log"

    @property
    def environment(self) -> dict[str, str]:
        return {**os.environ, "PGPASSWORD": self.password}

    def url(self, database: str = "postgres") -> str:
        return f"postgresql://postgres:{self.password}@127.0.0.1:{self.port}/{database}"

    def run(self, program: str, *args: str) -> None:
        # fixed program names and our own arguments, no shell
        done = subprocess.run(  # noqa: S603  # nosec B603
            [local_pg.tool(program), *args],
            check=False,
            capture_output=True,
            env=self.environment,
        )
        if done.returncode:
            raise RuntimeError(f"{program} failed: {done.stderr.decode(errors='replace')[-2000:]}")

    def init(self, settings: dict[str, str]) -> None:
        if not port_is_free(self.port):
            raise SystemExit(f"Port {self.port} is in use.")
        secret = self.data.parent / f"{self.data.name}.pw"
        secret.write_text(self.password, encoding="ascii")
        try:
            self.run(
                "initdb", "-D", str(self.data), "-U", "postgres", "--pwfile", str(secret),
                "--auth", "scram-sha-256", "--encoding", "UTF8",
            )  # fmt: skip
        finally:
            secret.unlink()
        base = {
            "port": str(self.port),
            "listen_addresses": conf_value("127.0.0.1"),
            "shared_buffers": "128MB",
            "max_connections": "60",
        }
        self.configure({**base, **settings})

    def configure(self, settings: dict[str, str]) -> None:
        """Appended to postgresql.auto.conf: a later line wins."""
        with (self.data / "postgresql.auto.conf").open("a", encoding="utf-8") as conf:
            conf.write("".join(f"{key} = {value}\n" for key, value in settings.items()))

    def running(self) -> bool:
        if not (self.data / "PG_VERSION").exists():
            return False
        done = subprocess.run(  # noqa: S603  # nosec B603
            [local_pg.tool("pg_ctl"), "-D", str(self.data), "status"],
            check=False,
            capture_output=True,
        )
        return done.returncode == 0

    def start(self, wait_seconds: int = 300) -> None:
        # the server keeps the handles it inherits: no pipes, or this call would never return
        code = local_pg.run(
            local_pg.tool("pg_ctl"), "-D", str(self.data), "-l", str(self.log),
            "-t", str(wait_seconds), "-w", "start", quiet=True,
        )  # fmt: skip
        if code:
            raise RuntimeError(f"The cluster on {self.port} did not start. Read {self.log}")

    def stop(self, mode: str = "fast") -> None:
        if self.running():
            self.run("pg_ctl", "-D", str(self.data), "-m", mode, "-w", "stop")

    def base_backup(self, destination: Path, *extra: str) -> float:
        """pg_basebackup of this cluster into an empty folder. Returns the seconds it took."""
        began = time.perf_counter()
        self.run(
            "pg_basebackup", "-h", "127.0.0.1", "-p", str(self.port), "-U", "postgres",
            "-D", str(destination), "-X", "stream", "-c", "fast", "--no-password", *extra,
        )  # fmt: skip
        return time.perf_counter() - began

    async def connect(self, database: str = "postgres") -> asyncpg.Connection:
        return await asyncpg.connect(self.url(database), timeout=10)

    async def value(self, sql: str, *args: Any, database: str = "postgres") -> Any:
        conn = await self.connect(database)
        try:
            return await conn.fetchval(sql, *args)
        finally:
            await conn.close()

    async def wait_until(self, sql: str, seconds: float, database: str = "postgres") -> float:
        """Ask until the answer is true. Returns the seconds waited."""
        began = time.perf_counter()
        while time.perf_counter() - began < seconds:
            try:
                if await self.value(sql, database=database):
                    return time.perf_counter() - began
            except (OSError, asyncpg.PostgresError, TimeoutError):
                pass
            await asyncio.sleep(0.2)
        raise RuntimeError(f"Port {self.port}: still not true after {seconds} s: {sql}")
