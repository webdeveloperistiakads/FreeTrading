"""A private PostgreSQL 16 for this computer, on port 5544, made from the installed program.

    uv run python -m scripts.local_pg init     # once: makes the data folder and the settings
    uv run python -m scripts.local_pg start
    uv run python -m scripts.local_pg status
    uv run python -m scripts.local_pg stop

It never touches the PostgreSQL that is already installed and running (port 5432). Development only:
production uses a managed database (docs/db-setup.md).

The data folder is %LOCALAPPDATA%\\freya-pg16 (or LOCAL_PG_DIR); the program folder is PG_BIN, or
the usual PostgreSQL 16 folder. The superuser password is made here and written to backend/.env as
LOCAL_PG_SUPERUSER_URL; it is never printed.

Phase: D0
"""

import argparse
import os
import secrets
import shutil
import subprocess  # nosec B404
import tempfile
from pathlib import Path

from scripts.env_file import ENV_FILE, set_values

PORT = 5544
CONF_NAME = "freya.conf"
# Slow query logging never prints the values of a query: they can hold phone numbers.
SETTINGS = f"""# Written by scripts/local_pg.py (development). docs/db-setup.md explains each line.
port = {PORT}
listen_addresses = 'localhost'
max_connections = 100
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 8MB
maintenance_work_mem = 128MB

shared_preload_libraries = 'pg_stat_statements,auto_explain'
pg_stat_statements.track = top
track_io_timing = on

log_min_duration_statement = 200ms
log_parameter_max_length = 0
log_parameter_max_length_on_error = 0
# development only: the plan of every statement slower than 200 ms
auto_explain.log_min_duration = 200ms
auto_explain.log_parameter_max_length = 0

logging_collector = on
log_directory = 'log'
log_filename = 'postgresql-%a.log'
log_truncate_on_rotation = on
log_rotation_age = 1d
"""


def data_dir() -> Path:
    given = os.environ.get("LOCAL_PG_DIR")
    if given:
        return Path(given)
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "freya-pg16"


def tool(name: str) -> str:
    folders = [
        os.environ.get("PG_BIN"),
        "C:/Program Files/PostgreSQL/16/bin",
        "/usr/lib/postgresql/16/bin",
    ]
    for folder in folders:
        if folder:
            found = shutil.which(name, path=folder)
            if found:
                return found
    found = shutil.which(name)
    if not found:
        raise SystemExit(f"{name} was not found. Set PG_BIN to PostgreSQL 16's bin folder.")
    return found


def run(*command: str, quiet: bool = False) -> int:
    output = subprocess.DEVNULL if quiet else None
    # fixed program names and our own arguments, no shell
    return subprocess.run(command, check=False, stdout=output).returncode  # noqa: S603  # nosec B603


def init() -> str:
    folder = data_dir()
    if (folder / "PG_VERSION").exists():
        return f"Already there: {folder}"
    password = secrets.token_hex(24)
    handle, name = tempfile.mkstemp()
    try:
        with os.fdopen(handle, "w") as file:
            file.write(password)
        code = run(
            tool("initdb"), "-D", str(folder), "-U", "postgres", "--pwfile", name,
            "--auth", "scram-sha-256", "--encoding", "UTF8",
            quiet=True,
        )  # fmt: skip
    finally:
        os.unlink(name)
    if code:
        raise SystemExit("initdb failed.")
    (folder / CONF_NAME).write_text(SETTINGS, encoding="utf-8")
    with (folder / "postgresql.conf").open("a", encoding="utf-8") as conf:
        conf.write(f"\ninclude = '{CONF_NAME}'\n")
    set_values(
        {"LOCAL_PG_SUPERUSER_URL": f"postgresql://postgres:{password}@localhost:{PORT}/postgres"}
    )
    return f"Made {folder}. The superuser address is in {ENV_FILE.name}."


def start() -> str:
    folder = data_dir()
    if not (folder / "PG_VERSION").exists():
        raise SystemExit("Run init first.")
    (folder / CONF_NAME).write_text(SETTINGS, encoding="utf-8")
    if run(tool("pg_ctl"), "-D", str(folder), "status", quiet=True) == 0:
        return f"Already running on port {PORT}."
    log = str(folder / "start.log")
    if run(tool("pg_ctl"), "-D", str(folder), "-l", log, "-w", "start", quiet=True):
        raise SystemExit(f"It did not start. Read {log}")
    return f"Running on port {PORT}."


def stop() -> str:
    run(tool("pg_ctl"), "-D", str(data_dir()), "-m", "fast", "-w", "stop", quiet=True)
    return "Stopped."


def status() -> str:
    running = run(tool("pg_ctl"), "-D", str(data_dir()), "status", quiet=True) == 0
    return f"{'Running' if running else 'Not running'} (port {PORT}, data in {data_dir()})."


def main() -> None:
    parser = argparse.ArgumentParser(description="Private local PostgreSQL 16 on port 5544.")
    parser.add_argument("action", choices=("init", "start", "stop", "status"))
    action = parser.parse_args().action
    print({"init": init, "start": start, "stop": stop, "status": status}[action]())


if __name__ == "__main__":
    main()
