"""The current six digit code of the development admin, when no phone app is at hand.

    uv run python -m scripts.dev_totp

It reads the secret that scripts.create_dev_admin wrote to var/dev-admin-totp.txt (not in Git).
Development only.

Phase: admin 2
"""

from pathlib import Path

from app.core import clock, totp
from app.core.config import get_settings

SECRET_FILE = Path(__file__).resolve().parents[1] / "var" / "dev-admin-totp.txt"


def current() -> str:
    if get_settings().ENV != "development":
        raise SystemExit("Refusing: this script only runs when ENV is development.")
    if not SECRET_FILE.is_file():
        raise SystemExit("No secret yet: run  uv run python -m scripts.create_dev_admin  first.")
    secret = SECRET_FILE.read_text(encoding="utf-8").strip()
    now = clock.utcnow()
    left = totp.PERIOD - int(now.timestamp()) % totp.PERIOD
    return f"{totp.code_at(secret, totp.step_of(now))}  (new code in {left} seconds)"


if __name__ == "__main__":
    print(current())
