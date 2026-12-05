"""The one commission rule. Every rate and every commission amount comes from here.

At launch (PLANS_ENABLED false) every shop pays COMMISSION_RATE_BPS: a shop's own rate and a
plan's rate stay stored, but are not used. With PLANS_ENABLED true: the shop's own rate, else
its plan's, else COMMISSION_RATE_BPS.

What an order was charged is booked on it when it is placed. Nothing here is applied to it again:
a refund gives back its share of the booked amount (commission_back).

Phase: 9
"""

from typing import NamedTuple

from app.core.config import get_settings


class Commission(NamedTuple):
    poisha: int
    bps: int


def commission_rate(own_bps: int | None = None, plan_bps: int | None = None) -> int:
    """The rate, in basis points (1000 = 10 percent), a shop pays on a new order."""
    settings = get_settings()
    if settings.PLANS_ENABLED:
        if own_bps is not None:
            return own_bps
        if plan_bps is not None:
            return plan_bps
    return settings.COMMISSION_RATE_BPS


def commission_for(amount_poisha: int, basis_points: int) -> int:
    """Rounded to the nearest poisha, half up, in whole numbers."""
    return (amount_poisha * basis_points + 5000) // 10_000


def order_commission(
    goods_poisha: int, own_bps: int | None = None, plan_bps: int | None = None
) -> Commission:
    """The commission on the goods one shop has in a new order, and the rate to book with it."""
    bps = commission_rate(own_bps, plan_bps)
    return Commission(commission_for(goods_poisha, bps), bps)


def commission_back(refund_poisha: int, goods_poisha: int, booked_poisha: int) -> int:
    """The commission a refund gives back: the same share of what was booked on the order as the
    refund is of its goods, rounded half up. Today's rule plays no part."""
    if goods_poisha <= 0:
        return 0
    return (refund_poisha * booked_poisha * 2 + goods_poisha) // (2 * goods_poisha)
