"""What a member of staff may choose as a password.

Phase: admin 2
"""

from functools import lru_cache
from pathlib import Path

MIN_LENGTH = 12
MAX_LENGTH = 128
_LIST = Path(__file__).parent / "data" / "common_passwords.txt"


@lru_cache
def common_passwords() -> frozenset[str]:
    return frozenset(_LIST.read_text(encoding="utf-8").split())


def _plain(text: str) -> str:
    return "".join(text.casefold().split())


def password_problem(password: str, *, name: str, email: str | None) -> str | None:
    """Why this password is refused, or None."""
    if len(password) < MIN_LENGTH:
        return f"Use {MIN_LENGTH} characters or more."
    if len(password) > MAX_LENGTH:
        return f"Use at most {MAX_LENGTH} characters."
    typed = _plain(password)
    own = {_plain(name)}
    if email:
        own |= {_plain(email), _plain(email.split("@")[0])}
    if typed in own:
        return "The password must not be your name or email address."
    if password.casefold() in common_passwords() or typed in common_passwords():
        return "This password is too common. Choose another."
    if len(set(typed)) < 5:
        return "This password repeats the same few characters. Choose another."
    return None
