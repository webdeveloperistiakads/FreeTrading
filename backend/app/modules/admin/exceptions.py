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


# ------------------------------------------------------------------ admin phase 2
class SignInFailed(AdminError):
    """Wrong, unknown, locked, disabled, deleted or only invited: always these words."""

    def __init__(self) -> None:
        super().__init__("sign_in_failed", "The email or password is not right.", 401)


class WrongStaffCode(AdminError):
    def __init__(self) -> None:
        super().__init__("wrong_code", "That code is not right.", 401)


class SetupRequired(AdminError):
    def __init__(self) -> None:
        super().__init__(
            "two_factor_setup_required", "Set up the authenticator app before anything else.", 403
        )


class StepUpRequired(AdminError):
    def __init__(self) -> None:
        super().__init__("step_up_required", "Confirm with your two-factor code first.", 403)


class InviteInvalid(AdminError):
    def __init__(self) -> None:
        super().__init__(
            "invite_invalid", "This invite link does not work. Ask for a new one.", 400
        )


class WeakPassword(AdminError):
    def __init__(self, problem: str) -> None:
        super().__init__("weak_password", problem, 422)


class SelfAction(AdminError):
    def __init__(self) -> None:
        super().__init__("self_action", "You cannot do this to your own account.", 409)


class OwnerRoleRefused(AdminError):
    def __init__(self) -> None:
        super().__init__(
            "owner_role", "The Owner role cannot be given here. Use Transfer ownership.", 422
        )


class UnknownRole(AdminError):
    def __init__(self) -> None:
        super().__init__("unknown_role", "That role does not exist.", 422)


class WrongConfirmation(AdminError):
    def __init__(self) -> None:
        super().__init__(
            "confirmation_wrong", "Type the person's work email exactly to confirm.", 422
        )


class WrongStatus(AdminError):
    def __init__(self, message: str) -> None:
        super().__init__("wrong_status", message, 409)


class MemberNotFound(AdminError):
    def __init__(self) -> None:
        super().__init__("not_found", "No such member of staff.", 404)


class StaffSessionNotFound(AdminError):
    def __init__(self) -> None:
        super().__init__("session_not_found", "No such session.", 404)


class EmailNotConfigured(AdminError):
    def __init__(self) -> None:
        super().__init__(
            "email_not_configured", "No email provider is set up, so no invite can be sent.", 503
        )


# ------------------------------------------------------------------ admin phase 3
class AccessOwnerOnly(PermissionDenied):
    """Access and security belongs to the owner alone."""

    def __init__(self) -> None:
        super().__init__("access", "approve")


class WrongPathConfirmation(AdminError):
    def __init__(self, words: str) -> None:
        super().__init__("confirmation_wrong", f"Type {words} exactly to confirm.", 422)


class TooManyPathChanges(AdminError):
    def __init__(self, a_day: int) -> None:
        super().__init__(
            "too_many_changes", f"The link can be changed {a_day} times a day. Try tomorrow.", 429
        )


class BadAddress(AdminError):
    def __init__(self, problem: str) -> None:
        super().__init__("bad_address", problem, 422)


class AddressNotAllowed(AdminError):
    def __init__(self, problem: str) -> None:
        super().__init__("allowlist_refused", problem, 409)


class WouldLockYouOut(AddressNotAllowed):
    def __init__(self, address: str | None) -> None:
        super().__init__(
            f"Refused: your own address ({address or 'unknown'}) would not be on the list, "
            "and you would be locked out at once."
        )


class AllowListEntryNotFound(AdminError):
    def __init__(self) -> None:
        super().__init__("not_found", "No such entry.", 404)
