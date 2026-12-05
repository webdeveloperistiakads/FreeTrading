"""Errors raised by support.

Phase: 7
"""

from app.core.errors import AppError


class SupportError(AppError):
    """Base error for the support module."""


class TicketNotFound(SupportError):
    def __init__(self) -> None:
        super().__init__("ticket_not_found", "That ticket does not exist.", 404)


class TicketClosed(SupportError):
    def __init__(self) -> None:
        super().__init__("ticket_closed", "This ticket is closed. Please open a new one.", 409)


class NotStaff(SupportError):
    def __init__(self) -> None:
        super().__init__("not_staff", "A ticket can only be given to support or admin staff.", 400)


class LoginToAttach(SupportError):
    def __init__(self) -> None:
        super().__init__("login_to_attach", "Log in to add a photo.", 401)
