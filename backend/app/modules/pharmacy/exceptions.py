"""Errors raised by pharmacy.

Phase: 7
"""

from app.core.errors import AppError


class PharmacyError(AppError):
    """Base error for the pharmacy module."""


class PrescriptionNotFound(PharmacyError):
    def __init__(self) -> None:
        super().__init__("prescription_not_found", "That prescription does not exist.", 404)


class AlreadyDecided(PharmacyError):
    def __init__(self, status: str) -> None:
        super().__init__(
            "prescription_decided",
            f"This prescription is already {status}.",
            409,
            {"status": status},
        )


class InvalidExpiry(PharmacyError):
    def __init__(self) -> None:
        super().__init__(
            "invalid_expiry", "Choose an end date after today and within one year.", 400
        )


class TooManyWaiting(PharmacyError):
    def __init__(self) -> None:
        super().__init__(
            "too_many_waiting",
            "You have several prescriptions waiting. A pharmacist will check them first.",
            409,
        )
