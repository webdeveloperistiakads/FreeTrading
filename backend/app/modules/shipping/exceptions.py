"""Errors raised by shipping.

Phase: 1, 5
"""

from app.core.errors import AppError


class ShippingError(AppError):
    """Base error for the shipping module."""


class UnknownDeliveryZone(ShippingError):
    def __init__(self, key: str) -> None:
        super().__init__(
            "delivery_zone_not_found", "We cannot deliver to that area yet.", 404, {"zone": key}
        )


class NotReadyToBook(ShippingError):
    def __init__(self, status: str) -> None:
        super().__init__(
            "not_ready_to_book",
            "Mark the order as packed before booking a courier.",
            409,
            {"status": status},
        )


class PickupAddressMissing(ShippingError):
    def __init__(self) -> None:
        super().__init__(
            "pickup_address_missing",
            "Add your pickup address in the shop profile before booking a courier.",
            409,
        )


class AlreadyBooked(ShippingError):
    def __init__(self) -> None:
        super().__init__("already_booked", "A courier is already booked for this order.", 409)


class LabelUnavailable(ShippingError):
    def __init__(self, message: str = "The label is ready once a courier is booked.") -> None:
        super().__init__("label_unavailable", message, 409)


class PackingSlipUnavailable(ShippingError):
    def __init__(self) -> None:
        super().__init__(
            "pdf_unavailable", "We could not make the packing slip just now. Try again.", 503
        )


class ShipmentNotFound(ShippingError):
    def __init__(self) -> None:
        super().__init__("shipment_not_found", "We do not know that parcel.", 404)
