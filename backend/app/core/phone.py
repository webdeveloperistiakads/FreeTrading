"""Bangladesh phone numbers: normalise to E.164 and mask for logs.

Phase: 1
"""

import re

_BD_MOBILE = re.compile(r"^(?:\+?88)?(01[3-9]\d{8})$")


def normalize_phone(raw: str) -> str | None:
    """Accept 01XXXXXXXXX, 8801XXXXXXXXX or +8801XXXXXXXXX (operators 013-019).

    Returns +8801XXXXXXXXX, or None when the number is not valid.
    """
    cleaned = re.sub(r"[\s\-()]", "", raw)
    match = _BD_MOBILE.match(cleaned)
    return f"+88{match.group(1)}" if match else None


def mask_phone(raw: str) -> str:
    """+8801712345678 -> +88017•••••678. Anything that is not a phone number is returned as is."""
    normalized = normalize_phone(raw)
    if normalized is None:
        return raw
    return f"{normalized[:6]}{'•' * 5}{normalized[-3:]}"
