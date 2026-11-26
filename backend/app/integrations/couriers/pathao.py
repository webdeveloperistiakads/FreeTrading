"""Pathao merchant API (OAuth client credentials with token refresh).

Phase: 5

NOT TESTED AGAINST THE REAL SERVICE: we have no credentials yet. Check every path and field name
against the current Pathao merchant documentation before switching COURIERS_MODE to live.
"""

import time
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

STATUSES: dict[str, str] = {
    "picked": "picked",
    "picked_up": "picked",
    "in_transit": "in_transit",
    "at_the_sorting_hub": "in_transit",
    "received_at_last_mile_hub": "in_transit",
    "assigned_for_delivery": "out_for_delivery",
    "out_for_delivery": "out_for_delivery",
    "delivered": "delivered",
    "partial_delivery": "delivered",
    "delivery_failed": "failed",
    "return": "returned",
    "returned": "returned",
    "paid_return": "returned",
}
DELIVERY_TYPE_NORMAL = 48
ITEM_TYPE_PARCEL = 2

# one token per process, refreshed shortly before it ends
_token: dict[str, Any] = {}


def map_status(value: str) -> str | None:
    key = normalise_key(value).removeprefix("order_")
    return STATUSES.get(key)


class PathaoCourier(Courier, WebhookReader):
    name = "pathao"

    def _url(self, path: str) -> str:
        base = get_settings().PATHAO_BASE_URL.rstrip("/")
        if not base:
            raise CourierError("PATHAO_BASE_URL is not set")
        return f"{base}/aladdin/api/v1/{path}"

    async def _access_token(self) -> str:
        s = get_settings()
        if _token.get("expires", 0) > time.time() + 60:
            return str(_token["access"])
        if not (s.PATHAO_CLIENT_ID and s.PATHAO_CLIENT_SECRET):
            raise CourierError("PATHAO_CLIENT_ID and PATHAO_CLIENT_SECRET are not set")
        credentials = {"client_id": s.PATHAO_CLIENT_ID, "client_secret": s.PATHAO_CLIENT_SECRET}
        grant: dict[str, str] = {"grant_type": "client_credentials"}
        if _token.get("refresh"):
            grant = {"grant_type": "refresh_token", "refresh_token": str(_token["refresh"])}
        try:
            body = await http.request("POST", self._url("issue-token"), json=credentials | grant)
        except CourierError:
            if "refresh_token" not in grant:
                raise
            _token.clear()  # the refresh token ran out: start again with the credentials
            return await self._access_token()
        _token.update(
            access=body["access_token"],
            refresh=body.get("refresh_token"),
            expires=time.time() + int(body.get("expires_in", 3600)),
        )
        return str(_token["access"])

    async def _call(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {await self._access_token()}",
            "Accept": "application/json",
        }
        body = await http.request(method, self._url(path), headers=headers, **kwargs)
        data = body.get("data")
        if not isinstance(data, dict):
            raise CourierError("Pathao sent no data")
        return data

    async def quote(self, destination: Place, weight_grams: int) -> int:
        data = await self._call(
            "POST",
            "merchant/price-plan",
            json={
                "store_id": get_settings().PATHAO_STORE_ID,
                "item_type": ITEM_TYPE_PARCEL,
                "delivery_type": DELIVERY_TYPE_NORMAL,
                "item_weight": max(0.5, weight_grams / 1000),
                "recipient_city": destination.district,
                "recipient_zone": destination.area,
            },
        )
        return round(float(data.get("final_price", data.get("price", 0))) * 100)

    async def book(self, shipment: ShipmentRequest) -> Booking:
        d = shipment.destination
        data = await self._call(
            "POST",
            "orders",
            json={
                "store_id": get_settings().PATHAO_STORE_ID,
                "merchant_order_id": shipment.reference,
                "recipient_name": shipment.recipient_name,
                "recipient_phone": local_phone(shipment.recipient_phone),
                "recipient_address": f"{d.address}, {d.area}, {d.district}",
                "delivery_type": DELIVERY_TYPE_NORMAL,
                "item_type": ITEM_TYPE_PARCEL,
                "item_quantity": shipment.quantity,
                "item_weight": max(0.5, shipment.weight_grams / 1000),
                "item_description": shipment.description[:250],
                "special_instruction": shipment.note or "",
                "amount_to_collect": taka(shipment.cod_amount_poisha),
            },
        )
        consignment = str(data.get("consignment_id") or "")
        if not consignment:
            raise CourierError("Pathao did not return a consignment id")
        return Booking(consignment, consignment, round(float(data.get("delivery_fee", 0)) * 100))

    async def track(self, consignment_id: str, tracking_code: str) -> CourierUpdate | None:
        data = await self._call("GET", f"orders/{consignment_id}/info")
        raw = str(data.get("order_status") or "")
        if not raw:
            return None
        return CourierUpdate(
            status=map_status(raw),
            provider_status=raw,
            consignment_id=consignment_id,
            tracking_code=tracking_code,
            occurred_at=parse_time(data.get("updated_at")),
            raw=data,
        )

    async def cancel(self, consignment_id: str, tracking_code: str) -> None:
        raise CourierError("Cancel this Pathao booking in the Pathao merchant panel.")

    @staticmethod
    def verify_webhook(headers: Mapping[str, str], query: Mapping[str, str]) -> bool:
        return secret_matches(
            get_settings().PATHAO_WEBHOOK_SECRET, headers.get("x-pathao-signature")
        )

    @staticmethod
    def parse_webhook(payload: dict[str, Any]) -> CourierUpdate | None:
        consignment = payload.get("consignment_id")
        raw = str(payload.get("event") or payload.get("order_status") or "")
        if not consignment or not raw:
            return None
        return CourierUpdate(
            status=map_status(raw),
            provider_status=raw,
            consignment_id=str(consignment),
            tracking_code=str(consignment),
            occurred_at=parse_time(payload.get("updated_at") or payload.get("timestamp")),
            raw=payload,
        )
