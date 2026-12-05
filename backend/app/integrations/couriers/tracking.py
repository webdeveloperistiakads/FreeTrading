"""Where a customer or shop can follow a parcel, from the tracking code the courier gave.

Phase: seller center, real API check

Only the couriers whose public page needs nothing but the code are listed. Pathao's page also asks
for the receiver's phone number, so no link is made for it, and none for "manual" (the shop's own
delivery). In fake mode (development) there is no real parcel, so there is no link.
"""

from urllib.parse import quote

from app.core.config import get_settings

PAGES = {
    "steadfast": "https://steadfast.com.bd/t/{code}",
    "redx": "https://redx.com.bd/track-parcel/?trackingId={code}",
}


def tracking_url(courier: str, code: str | None) -> str | None:
    if not code or courier not in PAGES or get_settings().COURIERS_MODE != "live":
        return None
    return PAGES[courier].format(code=quote(code, safe=""))
