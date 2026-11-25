"""Errors raised by locations.

Phase: 1
"""

import uuid

from app.core.errors import AppError


class LocationsError(AppError):
    """Base error for the locations module."""


class DivisionNotFound(LocationsError):
    def __init__(self, division_id: uuid.UUID) -> None:
        super().__init__(
            "division_not_found",
            "That division does not exist.",
            404,
            {"division_id": str(division_id)},
        )


class DistrictNotFound(LocationsError):
    def __init__(self, district_id: uuid.UUID) -> None:
        super().__init__(
            "district_not_found",
            "That district does not exist.",
            404,
            {"district_id": str(district_id)},
        )


class UpazilaNotFound(LocationsError):
    def __init__(self, upazila_id: uuid.UUID) -> None:
        super().__init__(
            "upazila_not_found",
            "That upazila does not exist.",
            404,
            {"upazila_id": str(upazila_id)},
        )
