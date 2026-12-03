"""Errors raised by admin.

Phase: 6
"""

from app.core.errors import AppError


class AdminError(AppError):
    """Base error for the admin module."""


class PermissionDenied(AdminError):
    def __init__(self, key: str, level: str) -> None:
        super().__init__(
            "forbidden",
            "You do not have permission to do this.",
            403,
            details={"permission": f"{key}:{level}"},
        )


class OwnerOnly(PermissionDenied):
    """Only the owner creates, changes, disables or deletes staff."""

    def __init__(self) -> None:
        super().__init__("team", "approve")


class OwnerProtected(AdminError):
    def __init__(self) -> None:
        super().__init__("owner_protected", "The owner's account cannot be changed here.", 409)


class OwnerExists(AdminError):
    def __init__(self) -> None:
        super().__init__("owner_exists", "There is an owner already. There can be only one.", 409)


class NotStaff(AdminError):
    def __init__(self) -> None:
        super().__init__("not_staff", "That account is not a member of staff.", 404)


class UnknownPermission(AdminError):
    def __init__(self) -> None:
        super().__init__("unknown_permission", "That permission or level does not exist.", 422)


class NotForThisRole(AdminError):
    def __init__(self, key: str) -> None:
        super().__init__(
            "not_for_this_role", f"This role can never be given the {key} permission.", 409
        )
