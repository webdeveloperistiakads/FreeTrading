"""Read and write single lines of backend/.env for the local database scripts. Values are secrets:
they are never printed.

Phase: D0
"""

from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def read_values(path: Path | None = None) -> dict[str, str]:
    path = path or ENV_FILE
    if not path.exists():
        return {}
    found = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            found[key.strip()] = value.strip()
    return found


def set_values(values: dict[str, str], path: Path | None = None) -> None:
    """Replace these lines (or add them); every other line stays as it is."""
    path = path or ENV_FILE
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    left = dict(values)
    for index, line in enumerate(lines):
        key = line.split("=", 1)[0].strip()
        if not line.startswith("#") and key in left:
            lines[index] = f"{key}={left.pop(key)}"
    lines += [f"{key}={value}" for key, value in left.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
