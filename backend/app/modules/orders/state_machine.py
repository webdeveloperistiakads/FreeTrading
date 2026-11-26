"""Allowed status moves of a seller order, and the overall status of an order.

Phase: 4

    pending -> confirmed -> packed -> handed_to_courier -> out_for_delivery -> delivered
    pending, confirmed or packed -> cancelled                  (stock released)
    out_for_delivery -> delivery_failed -> returned_to_seller  (stock added back)
    delivered -> (returns module, Phase 7)

Pure rules only: no database here.
"""

from collections.abc import Iterable

from app.core.errors import AppError

SELLER_ORDER_STATUSES = (
    "pending",
    "confirmed",
    "packed",
    "handed_to_courier",
    "out_for_delivery",
    "delivered",
    "cancelled",
    "delivery_failed",
    "returned_to_seller",
)

ORDER_STATUSES = (
    "pending",
    "confirmed",
    "processing",
    "shipped",
    "out_for_delivery",
    "partially_delivered",
    "delivered",
    "delivery_failed",
    "returned",
    "cancelled",
)

ACTOR_TYPES = ("customer", "seller", "admin", "courier", "system")

MOVES: dict[str, frozenset[str]] = {
    "pending": frozenset({"confirmed", "cancelled"}),
    "confirmed": frozenset({"packed", "cancelled"}),
    "packed": frozenset({"handed_to_courier", "cancelled"}),
    "handed_to_courier": frozenset({"out_for_delivery"}),
    "out_for_delivery": frozenset({"delivered", "delivery_failed"}),
    "delivery_failed": frozenset({"returned_to_seller"}),
    "delivered": frozenset(),
    "returned_to_seller": frozenset(),
    "cancelled": frozenset(),
}

CANCELLABLE = frozenset(status for status, to in MOVES.items() if "cancelled" in to)


class InvalidStatusMove(AppError):
    def __init__(self, current: str, wanted: str) -> None:
        super().__init__(
            "invalid_status_move",
            f"An order that is {current.replace('_', ' ')} cannot become "
            f"{wanted.replace('_', ' ')}.",
            409,
            {"from": current, "to": wanted},
        )


def check_move(current: str, wanted: str) -> None:
    """Raise 409 invalid_status_move unless the move is allowed."""
    if wanted not in MOVES.get(current, frozenset()):
        raise InvalidStatusMove(current, wanted)


def overall_status(statuses: Iterable[str]) -> str:
    """The status of the whole order, from its seller orders. Cancelled parcels are ignored unless
    every parcel is cancelled."""
    every = list(statuses)
    live = [s for s in every if s != "cancelled"]
    if not live:
        return "cancelled" if every else "pending"
    found = set(live)
    if found == {"delivered"}:
        return "delivered"
    if "delivered" in found:
        return "partially_delivered"
    if found == {"returned_to_seller"}:
        return "returned"
    if "out_for_delivery" in found:
        return "out_for_delivery"
    if "handed_to_courier" in found:
        return "shipped"
    if found <= {"delivery_failed", "returned_to_seller"}:
        return "delivery_failed"
    if found == {"pending"}:
        return "pending"
    if found == {"confirmed"}:
        return "confirmed"
    return "processing"
