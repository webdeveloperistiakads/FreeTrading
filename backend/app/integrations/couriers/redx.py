"""RedX open API (access token).

Phase: 5

NOT TESTED AGAINST THE REAL SERVICE: we have no credentials yet. Check every path and field name
against the current RedX documentation before switching COURIERS_MODE to live. RedX does not sign
its webhooks: the secret is part of the webhook address (?token=...) or the X-Redx-Secret header.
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
    fee_poisha,
    local_phone,
    normalise_key,
    parse_time,
    secret_matches,
    taka,
)

STATUSES: dict[str, str] = {
    "picked_up": "picked",
    "received_at_hub": "in_transit",
    "in_transit": "in_transit",
    "delivery_in_progress": "out_for_delivery",
    "out_for_delivery": "out_for_delivery",
    "delivered": "delivered",
    "partial_delivered": "delivered",
    "delivery_failed": "failed",
    "agent_hold": "failed",
    "returned": "returned",
}


def map_status(value: str) -> str | None:
    return STATUSES.get(normalise_key(value))


class RedxCourier(Courier, WebhookReader):
    name = "redx"

    async def _call(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        s = get_settings()
        if not (s.REDX_BASE_URL and s.REDX_TOKEN):
            raise CourierError("The RedX settings are not complete")
        headers = {"API-ACCESS-TOKEN": f"Bearer {s.REDX_TOKEN}"}
        url = f"{s.REDX_BASE_URL.rstrip('/')}/{path}"
        return await http.request(method, url, headers=headers, **kwargs)

    async def _area_id(self, place: Place) -> int:
        """RedX needs its own area number."""
        body = await self._call("GET", "areas", params={"district_name": place.district})
        wanted = {normalise_key(place.area), normalise_key(place.upazila or "")}
        for area in body.get("areas", []):
            if normalise_key(str(area.get("name", ""))) in wanted:
                return int(area["id"])
        raise CourierError(f"RedX has no delivery area called {place.area} in {place.district}")

    async def quote(self, destination: Place, weight_grams: int) -> int:
        body = await self._call(
            "GET",
            "charge/charge_calculator",
            params={
                "delivery_area_id": await self._area_id(destination),
                "pickup_area_id": get_settings().REDX_PICKUP_STORE_ID,
                "cash_collection_amount": 0,
                "weight": weight_grams,
            },
        )
        return fee_poisha(body.get("deliveryCharge", 0))

    async def book(self, shipment: ShipmentRequest) -> Booking:
        d = shipment.destination
        body = await self._call(
            "POST",
            "parcel",
            json={
                "customer_name": shipment.recipient_name,
                "customer_phone": local_phone(shipment.recipient_phone),
                "customer_address": f"{d.address}, {d.area}, {d.district}",
                "delivery_area": d.area,
                "delivery_area_id": await self._area_id(d),
                "merchant_invoice_id": shipment.reference,
                "cash_collection_amount": taka(shipment.cod_amount_poisha),
                "parcel_weight": shipment.weight_grams,
                "value": taka(shipment.cod_amount_poisha),
                "instruction": shipment.note or "",
                "pickup_store_id": get_settings().REDX_PICKUP_STORE_ID,
            },
        )
        tracking = str(body.get("tracking_id") or "")
        if not tracking:
            raise CourierError("RedX did not return a tracking id")
        return Booking(tracking, tracking, 0)

    async def track(self, consignment_id: str, tracking_code: str) -> CourierUpdate | None:
        body = await self._call("GET", f"parcel/info/{tracking_code}")
        parcel = body.get("parcel")
        raw = str(parcel.get("status") or "") if isinstance(parcel, dict) else ""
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
        raise CourierError("Cancel this RedX booking in the RedX panel.")

    @staticmethod
    def verify_webhook(headers: Mapping[str, str], query: Mapping[str, str]) -> bool:
        given = headers.get("x-redx-secret") or query.get("token")
        return secret_matches(get_settings().REDX_WEBHOOK_SECRET, given)

    @staticmethod
    def parse_webhook(payload: dict[str, Any]) -> CourierUpdate | None:
        tracking = payload.get("tracking_number") or payload.get("tracking_id")
        raw = str(payload.get("status") or "")
        if not tracking or not raw:
            return None
        return CourierUpdate(
            status=map_status(raw),
            provider_status=raw,
            consignment_id=str(tracking),
            tracking_code=str(tracking),
            occurred_at=parse_time(payload.get("timestamp")),
            raw=payload,
        )
