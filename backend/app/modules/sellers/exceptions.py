"""Errors raised by sellers.

Phase: 5
"""

from app.core.errors import AppError


class SellersError(AppError):
    """Base error for the sellers module."""


class NotASeller(SellersError):
    def __init__(self) -> None:
        super().__init__("not_a_seller", "You do not belong to a shop.", 403)


class PermissionMissing(SellersError):
    def __init__(self, permission: str) -> None:
        super().__init__(
            "permission_missing",
            f"Your shop account is not allowed to manage {permission}. Ask the shop owner.",
            403,
            {"permission": permission},
        )


class OwnerOnly(SellersError):
    def __init__(self) -> None:
        super().__init__("owner_only", "Only the shop owner can do this.", 403)


class AlreadySeller(SellersError):
    def __init__(self, message: str = "You already belong to a shop.") -> None:
        super().__init__("already_seller", message, 409)


class UserNotFound(SellersError):
    def __init__(self) -> None:
        super().__init__(
            "user_not_found",
            "No Freya account uses that number. Ask them to sign up first.",
            404,
        )


class MemberNotFound(SellersError):
    def __init__(self) -> None:
        super().__init__("member_not_found", "That person is not in your shop.", 404)


class CannotRemoveOwner(SellersError):
    def __init__(self) -> None:
        super().__init__("cannot_remove_owner", "The shop owner cannot be removed.", 409)


class KycLocked(SellersError):
    def __init__(self) -> None:
        super().__init__("kyc_locked", "Your documents are being checked or already approved.", 409)


class KycIncomplete(SellersError):
    def __init__(self, missing: list[str]) -> None:
        super().__init__(
            "kyc_incomplete",
            "Add your NID number, both sides of the NID and your trade licence before sending.",
            409,
            {"missing": missing},
        )


class InvalidDocument(SellersError):
    def __init__(self, message: str = "Upload a JPEG, PNG or PDF file up to 8 MB.") -> None:
        super().__init__("invalid_document", message, 400)


class PayoutAccountNotFound(SellersError):
    def __init__(self) -> None:
        super().__init__("payout_account_not_found", "That payout account does not exist.", 404)


class InvalidPayoutAccount(SellersError):
    def __init__(self, message: str) -> None:
        super().__init__("invalid_payout_account", message, 400)


class ShopNotActive(SellersError):
    def __init__(self) -> None:
        super().__init__(
            "shop_not_active",
            "Your shop is not approved yet, so you cannot publish products.",
            409,
        )


class ShopNotFound(SellersError):
    def __init__(self) -> None:
        super().__init__("shop_not_found", "That shop does not exist.", 404)


class InvalidShopStatus(SellersError):
    def __init__(self, current: str, wanted: str) -> None:
        super().__init__(
            "invalid_shop_status",
            f"A shop that is {current.replace('_', ' ')} cannot become {wanted}.",
            409,
            {"from": current, "to": wanted},
        )


class PlanNotFound(SellersError):
    def __init__(self) -> None:
        super().__init__("plan_not_found", "That plan is not offered.", 404)


class PlansOff(SellersError):
    def __init__(self, commission_bps: int) -> None:
        super().__init__(
            "plans_off",
            f"Plans are off: every shop pays the same {commission_bps / 100:g}% commission.",
            409,
        )


class PlanNameTaken(SellersError):
    def __init__(self) -> None:
        super().__init__("plan_name_taken", "Another plan already has this name.", 409)


class AlreadyOnPlan(SellersError):
    def __init__(self) -> None:
        super().__init__("already_on_plan", "Your shop is already on this plan.", 409)


class PlanLimitReached(SellersError):
    def __init__(self, limit: int) -> None:
        super().__init__(
            "plan_limit_reached",
            f"Your plan allows {limit} products. Remove one or choose a bigger plan.",
            409,
            {"limit": limit},
        )
