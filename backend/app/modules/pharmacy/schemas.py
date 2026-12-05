"""Pydantic request and response models for pharmacy.

Phase: 7
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

PRESCRIPTION_MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 5

PrescriptionStatus = Literal["pending", "approved", "rejected", "expired"]
PatientName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
Key = Annotated[str, StringConstraints(min_length=10, max_length=255)]


class UploadIn(BaseModel):
    content_type: Literal["image/jpeg", "image/png", "application/pdf"]
    size_bytes: int = Field(gt=0, le=PRESCRIPTION_MAX_BYTES)


class PrescriptionIn(BaseModel):
    file_key: Key
    # More pages of the same prescription.
    extra_file_keys: list[Key] = Field(default_factory=list, max_length=MAX_PAGES - 1)
    patient_name: PatientName
    notes: str = Field(default="", max_length=500)


class ApproveIn(BaseModel):
    expires_on: date
    # Leave out to allow any prescription medicine.
    allowed_product_ids: list[uuid.UUID] | None = Field(default=None, min_length=1, max_length=50)
    doctor_name: str | None = Field(default=None, max_length=120)
    issued_on: date | None = None


class RejectIn(BaseModel):
    reason: Reason


class PrescriptionOut(BaseModel):
    id: uuid.UUID
    status: PrescriptionStatus
    patient_name: str
    notes: str
    pages: int
    doctor_name: str | None
    issued_on: date | None
    expires_on: date | None
    rejection_reason: str | None
    created_at: datetime
    reviewed_at: datetime | None


class PrescriptionDetail(PrescriptionOut):
    # Signed links that work for 5 minutes. Empty once the files were removed.
    file_urls: list[str]
    allowed_product_ids: list[uuid.UUID] | None


class StaffPrescriptionRow(PrescriptionOut):
    customer_name: str
    customer_phone: str | None


class StaffPrescriptionDetail(PrescriptionDetail):
    customer_name: str
    customer_phone: str | None
