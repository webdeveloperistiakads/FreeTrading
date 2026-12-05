"""Steadfast courier API (API key and secret key).

Phase: 5

NOT TESTED AGAINST THE REAL SERVICE: we have no credentials yet. Check every path and field name
against the current Steadfast documentation before switching COURIERS_MODE to live.
"""

from collections.abc import Mapping
from typing import Any

from app.core.config import get_settings
from app.integrations.couriers import http
from app.integrations.couriers.base import (
    Booking,
    Courier,
    CourierError,
    CourierUpdate,
    Place,
    ShipmentRequest,
    WebhookReader,
    local_phone,
    normalise_key,
    parse_time,
    secret_matches,
    taka,
)

# "..._approval_pending" is not final, so it moves nothing.
STATUSES: dict[str, str] = {
    "picked": "picked",
    "in_transit": "in_transit",
    "pending": "in_transit",
    "out_for_delivery": "out_for_delivery",
    "delivered": "delivered",
    "partial_delivered": "delivered",
    "cancelled": "failed",
    "delivery_failed": "failed",
    "returned": "returned",
}


def map_status(value: str) -> str | None:
    return STATUSES.get(normalise_key(value))


class SteadfastCourier(Courier, WebhookReader):
    name = "steadfast"

    async def _call(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        s = get_settings()
        if not (s.STEADFAST_BASE_URL and s.STEADFAST_API_KEY and s.STEADFAST_SECRET):
            raise CourierError("The Steadfast settings are not complete")
        headers = {"Api-Key": s.STEADFAST_API_KEY, "Secret-Key": s.STEADFAST_SECRET}
        url = f"{s.STEADFAST_BASE_URL.rstrip('/')}/{path}"
        return await http.request(method, url, headers=headers, **kwargs)

    async def quote(self, destination: Place, weight_grams: int) -> int:
        """Steadfast has no price API: the charge is the one of the delivery zone."""
        s = get_settings()
        inside = destination.district.strip().lower() == "dhaka"
        return s.INSIDE_DHAKA_FEE_POISHA if inside else s.OUTSIDE_DHAKA_FEE_POISHA

    async def book(self, shipment: ShipmentRequest) -> Booking:
        d = shipment.destination
        body = await self._call(
            "POST",
            "create_order",
            json={
                "invoice": shipment.reference,
                "recipient_name": shipment.recipient_name,
                "recipient_phone": local_phone(shipment.recipient_phone),
                "recipient_address": f"{d.address}, {d.area}, {d.district}",
                "cod_amount": taka(shipment.cod_amount_poisha),
                "note": shipment.note or "",
            },
        )
        made = body.get("consignment")
        if not isinstance(made, dict) or not made.get("tracking_code"):
            raise CourierError(f"Steadfast refused the booking: {body.get('message', '')}")
        return Booking(str(made.get("consignment_id", "")), str(made["tracking_code"]), 0)

    async def track(self, consignment_id: str, tracking_code: str) -> CourierUpdate | None:
        body = await self._call("GET", f"status_by_trackingcode/{tracking_code}")
        raw = str(body.get("delivery_status") or "")
        if not raw:
            return None
        return CourierUpdate(
            status=map_status(raw),
            provider_status=raw,
            consignment_id=consignment_id,
            tracking_code=tracking_code,
            raw=body,
        )

    async def cancel(self, consignment_id: str, tracking_code: str) -> None:
        raise CourierError("Cancel this Steadfast booking in the Steadfast panel.")

    @staticmethod
    def verify_webhook(headers: Mapping[str, str], query: Mapping[str, str]) -> bool:
        scheme, _, token = headers.get("authorization", "").partition(" ")
        return scheme.lower() == "bearer" and secret_matches(
            get_settings().STEADFAST_WEBHOOK_TOKEN, token.strip()
        )

    @staticmethod
    def parse_webhook(payload: dict[str, Any]) -> CourierUpdate | None:
        consignment = payload.get("consignment_id")
        tracking = payload.get("tracking_code")
        raw = str(payload.get("status") or "")
        if not (consignment or tracking) or not raw:
            return None
        return CourierUpdate(
            status=map_status(raw),
            provider_status=raw,
            consignment_id=str(consignment) if consignment else None,
            tracking_code=str(tracking) if tracking else None,
            occurred_at=parse_time(payload.get("updated_at")),
            raw=payload,
        )
