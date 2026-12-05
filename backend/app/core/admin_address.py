"""The rules of the private admin address and of the office allow-list. Pure: no database.

Phase: admin 3
"""

import ipaddress
import re
import secrets
import string
from collections.abc import Iterable, Sequence

DEVELOPMENT_PATH = "staff-desk"  # development only: anybody could guess it
ALPHABET = string.ascii_lowercase + string.digits
NEW_LENGTH = 32
SHORTEST = 24
# whole addresses nobody may use outside development
BLOCKLIST = frozenset(
    {
        "admin", "administrator", "admins", "adminpanel", "admin-panel", "admin-area",
        "backend", "backoffice", "back-office", "console", "control", "controlpanel", "cpanel",
        "dashboard", "freya", "freya-trading", "freyatrading", "freyatradingbd", "hidden",
        "internal", "internal-admin", "login", "login-admin", "manage", "management", "manager",
        "moderator", "operations", "ops", "owner", "panel", "portal", "private", "root",
        "secret", "secure", "signin", "sign-in", "staff", "staff-desk", "staffdesk",
        "superadmin", "sysadmin", "system", "team", "webadmin", "wp-admin", "wp-login",
    }
)  # fmt: skip
# a long address built around one of these is still guessable
TELLING = ("admin", "staff", "freya", "login", "dashboard", "backoffice", "management")
_RANDOM = re.compile(rf"^[a-z0-9]{{{SHORTEST},64}}$")
_ANY = re.compile(r"^[a-z0-9-]{4,64}$")
_DIFFERENT_CHARACTERS = 10

Network = ipaddress.IPv4Network | ipaddress.IPv6Network
SMALLEST_PREFIX = {4: 24, 6: 64}  # the widest range that may be allowed


def guessable(path: str) -> bool:
    """True for anything that is not 24 or more letters and digits that look random."""
    value = path.strip().lower()
    return (
        value in BLOCKLIST
        or _RANDOM.match(path) is None
        or any(word in value for word in TELLING)
        or len(set(value)) < _DIFFERENT_CHARACTERS
    )


def usable(path: str, *, development: bool) -> bool:
    """May the admin be opened at this address?"""
    if development:
        return _ANY.match(path) is not None
    return not guessable(path)


def new_path() -> str:
    """32 characters from a-z and 0-9, from the operating system's random source."""
    while True:
        value = "".join(secrets.choice(ALPHABET) for _ in range(NEW_LENGTH))
        if not guessable(value):
            return value


def parse_entry(typed: str) -> Network:
    """One IPv4 or IPv6 address, or a range no wider than /24 (IPv4) or /64 (IPv6).
    ValueError says what is wrong, in words for the owner."""
    text = typed.strip()
    if "%" in text:
        raise ValueError("Leave out the part after the % sign.")
    try:
        network = ipaddress.ip_network(text, strict=False)
    except ValueError as exc:
        raise ValueError("That is not an internet address or range.") from exc
    if network.prefixlen < SMALLEST_PREFIX[network.version]:
        raise ValueError("That range is too wide. The widest allowed is /24 (IPv4) or /64 (IPv6).")
    if network.network_address.is_unspecified or network.network_address.is_multicast:
        raise ValueError("That address cannot be a visitor's address.")
    if isinstance(network, ipaddress.IPv6Network) and network.network_address.ipv4_mapped:
        raise ValueError("Type the IPv4 address itself.")
    return network


def covers(entries: Iterable[str], address: str | None) -> bool:
    """Is the address inside one of the saved entries? Anything unreadable is not."""
    if not address:
        return False
    try:
        found = ipaddress.ip_address(address.strip())
    except ValueError:
        return False
    if isinstance(found, ipaddress.IPv6Address) and found.ipv4_mapped:
        found = found.ipv4_mapped
    return any(found in ipaddress.ip_network(entry) for entry in entries)


def visitor_address(header_values: Sequence[str], count: int, socket: str | None) -> str | None:
    """The address the allow-list judges. count 0: the connection's own address, whatever the
    headers say. Otherwise the entry `count` from the right of the trusted header: each of our
    proxies appends one, and anything a visitor wrote is further left. Too few entries, or
    something that is no address: unknown (None), which no allow-list accepts."""
    if count == 0:
        return socket
    entries = [part.strip() for value in header_values for part in value.split(",")]
    if len(entries) < count:
        return None
    try:
        return str(ipaddress.ip_address(entries[-count]))
    except ValueError:
        return None
