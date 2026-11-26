"""Errors raised by promotions.

Phase: 3 (base), 4 (coupons and flash stock at checkout)
"""

import uuid

from app.core.errors import AppError
from app.core.money import format_tk


class PromotionsError(AppError):
    """Base error for the promotions module."""


class CouponInvalid(PromotionsError):
    def __init__(self, message: str = "That voucher code is not valid.") -> None:
        super().__init__("coupon_invalid", message, 400)


class CouponBelowMinimum(CouponInvalid):
    def __init__(self, minimum_poisha: int) -> None:
        super().__init__(f"This voucher needs an order of {format_tk(minimum_poisha)} or more.")


class CouponUsedUp(CouponInvalid):
    def __init__(self, message: str = "This voucher has been used up.") -> None:
        super().__init__(message)


class FlashSoldOut(PromotionsError):
    def __init__(self, variant_id: uuid.UUID, left: int) -> None:
        message = (
            f"Only {left} left at the flash sale price."
            if left > 0
            else "The flash sale stock is sold out."
        )
        super().__init__(
            "sold_out", message, 409, {"variant_id": str(variant_id), "available": left}
        )


class FlashSaleNotFound(PromotionsError):
    def __init__(self) -> None:
        super().__init__("flash_sale_not_found", "That flash sale does not exist.", 404)


class CouponNotFound(PromotionsError):
    def __init__(self) -> None:
        super().__init__("coupon_not_found", "That voucher does not exist.", 404)


class CouponCodeTaken(PromotionsError):
    def __init__(self) -> None:
        super().__init__("coupon_code_taken", "Another voucher already has this code.", 409)


class InvalidPromotion(PromotionsError):
    def __init__(self, message: str) -> None:
        super().__init__("invalid_promotion", message, 400)
