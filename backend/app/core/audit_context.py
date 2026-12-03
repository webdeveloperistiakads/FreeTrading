"""What every audit row needs to know about the request, and how it is made safe to keep.

Phase: admin 1

No full address is kept in a readable column: only a rough area and a salted hash (for lockout and
investigations). Sensitive values are masked before they are written.
"""

import hashlib
import hmac
import ipaddress
import re
import uuid
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings


@dataclass(frozen=True)
class RequestActor:
    user_id: uuid.UUID
    name: str
    ip: str | None
    user_agent: str | None


# set when a signed in person is recognised; read when an audit row is written
request_actor: ContextVar[RequestActor | None] = ContextVar("request_actor", default=None)

SENSITIVE = re.compile(
    r"password|token|secret|(^|_)(otp|code|nid|pin)($|_)|phone|e?mail|account_number|number_full|"
    r"address",
    re.IGNORECASE,
)
HIDDEN = "***"


def _masked_value(key: str, value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _masked_value(k, v) for k, v in value.items()}
    if isinstance(value, list):
        return [_masked_value(key, v) for v in value]
    if not SENSITIVE.search(key) or value is None or isinstance(value, bool):
        return value
    text = str(value)
    # the end of a phone or account number is enough to recognise it
    if re.search(r"phone|account", key, re.IGNORECASE) and len(text) > 4:
        return f"{HIDDEN}{text[-2:]}"
    return HIDDEN


def masked(values: dict[str, Any] | None) -> dict[str, Any] | None:
    if values is None:
        return None
    return {k: _masked_value(k, v) for k, v in values.items()}


def changed(
    before: dict[str, Any] | None, after: dict[str, Any] | None
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Of two pictures of one thing, only the fields that differ (a field only one side has
    stays: it is information, such as a reason)."""
    if before is None or after is None:
        return before, after
    same = {k for k in before.keys() & after.keys() if before[k] == after[k]}
    return (
        {k: v for k, v in before.items() if k not in same},
        {k: v for k, v in after.items() if k not in same},
    )


def hash_ip(ip: str) -> str:
    key = hashlib.sha256(b"freya-audit-ip:" + get_settings().JWT_SECRET.encode()).digest()
    return hmac.new(key, ip.strip().encode(), hashlib.sha256).hexdigest()


def area_of(ip: str) -> str:
    """A rough area. City or district needs a location database, which is not installed: until
    then only "this computer" and "private network" can be told."""
    try:
        address = ipaddress.ip_address(ip.strip())
    except ValueError:
        return "Unknown"
    if address.is_loopback:
        return "This computer"
    if address.is_private:
        return "Private network"
    return "Unknown"


_BROWSERS = (
    ("Edg/", "Edge"),
    ("OPR/", "Opera"),
    ("SamsungBrowser/", "Samsung Internet"),
    ("Firefox/", "Firefox"),
    ("Chrome/", "Chrome"),
    ("Safari/", "Safari"),
)
_SYSTEMS = (
    ("Android", "Android"),
    ("iPhone", "iOS"),
    ("iPad", "iOS"),
    ("Windows", "Windows"),
    ("Mac OS X", "macOS"),
    ("Linux", "Linux"),
)


def device_of(user_agent: str | None) -> str | None:
    """ "Chrome on Windows": the browser and the system, nothing that follows one machine."""
    if not user_agent:
        return None
    browser = next((name for mark, name in _BROWSERS if mark in user_agent), "Other browser")
    system = next((name for mark, name in _SYSTEMS if mark in user_agent), "other system")
    return f"{browser} on {system}"
