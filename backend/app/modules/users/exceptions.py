"""Errors raised by users.

Phase: 2
"""

import uuid

from app.core.errors import AppError


class UsersError(AppError):
    """Base error for the users module."""


class NoAccount(UsersError):
    def __init__(self) -> None:
        super().__init__(
            "no_account", "We could not find an account with that phone or email.", 404
        )


class PhoneTaken(UsersError):
    def __init__(self) -> None:
        super().__init__(
            "phone_taken", "This phone number already has an account. Please log in.", 409
        )


class EmailTaken(UsersError):
    def __init__(self) -> None:
        super().__init__("email_taken", "This email is already used by another account.", 409)


class AccountBlocked(UsersError):
    def __init__(self) -> None:
        super().__init__("account_blocked", "This account is blocked. Please contact support.", 403)


class WrongCurrentPassword(UsersError):
    def __init__(self) -> None:
        super().__init__("wrong_password", "Your current password is not right.", 400)


class AddressNotFound(UsersError):
    def __init__(self, address_id: uuid.UUID) -> None:
        super().__init__(
            "address_not_found",
            "That address does not exist.",
            404,
            {"address_id": str(address_id)},
        )


class InvalidLocation(UsersError):
    def __init__(self) -> None:
        super().__init__(
            "invalid_location",
            "The division, district and upazila do not match each other.",
            422,
        )


class TooManyAddresses(UsersError):
    def __init__(self, limit: int) -> None:
        super().__init__(
            "too_many_addresses", f"You can save up to {limit} addresses.", 409, {"limit": limit}
        )


class UserNotFound(UsersError):
    def __init__(self) -> None:
        super().__init__("user_not_found", "That account does not exist.", 404)


class OwnAccount(UsersError):
    def __init__(self) -> None:
        super().__init__("own_account", "Ask another admin to change your own account.", 409)
