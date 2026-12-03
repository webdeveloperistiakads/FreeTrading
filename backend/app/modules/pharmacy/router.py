"""HTTP endpoints only for pharmacy: read request, call service, return schema.

Phase: 7

  /prescriptions            the logged in person's own prescriptions
  /pharmacy/prescriptions   pharmacists and admins check them
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUserDep, may
from app.core.pagination import CursorPage
from app.core.private_files import FileLink
from app.core.rate_limit import limit
from app.modules.admin.schemas import Staff
from app.modules.pharmacy.dependencies import PharmacySvc
from app.modules.pharmacy.schemas import (
    ApproveIn,
    PrescriptionDetail,
    PrescriptionIn,
    PrescriptionOut,
    PrescriptionStatus,
    RejectIn,
    StaffPrescriptionDetail,
    StaffPrescriptionRow,
    UploadIn,
)

router = APIRouter()
staff_router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


@router.post("/upload-url", response_model=FileLink, summary="A signed link to PUT one page to")
async def upload_url(body: UploadIn, user: CurrentUserDep, service: PharmacySvc) -> FileLink:
    await limit(f"rx-upload:{user.id}", 40, 60 * 60)
    return await service.upload_url(user.id, body)


@router.post("", response_model=PrescriptionOut, status_code=201, summary="Send a prescription")
async def submit(
    body: PrescriptionIn, user: CurrentUserDep, service: PharmacySvc
) -> PrescriptionOut:
    await limit(f"rx-submit:{user.id}", 10, 60 * 60)
    return await service.submit(user.id, body)


@router.get("", response_model=CursorPage[PrescriptionOut], summary="My prescriptions")
async def mine(
    user: CurrentUserDep,
    service: PharmacySvc,
    cursor: str | None = None,
    limit_: Annotated[int, Query(alias="limit", ge=1, le=100)] = 20,
) -> CursorPage[PrescriptionOut]:
    return await service.mine(user.id, cursor, limit_)


@router.get("/{prescription_id}", response_model=PrescriptionDetail, summary="One of mine")
async def get_mine(
    prescription_id: uuid.UUID, user: CurrentUserDep, service: PharmacySvc
) -> PrescriptionDetail:
    return await service.get_mine(user.id, prescription_id)


@staff_router.get(
    "/prescriptions",
    response_model=CursorPage[StaffPrescriptionRow],
    summary="The queue, oldest first",
)
async def queue(
    staff: Annotated[Staff, may("pharmacy")],
    service: PharmacySvc,
    status: PrescriptionStatus = "pending",
    cursor: str | None = None,
    limit_: Annotated[int, Query(alias="limit", ge=1, le=100)] = 20,
) -> CursorPage[StaffPrescriptionRow]:
    return await service.queue(status, cursor, limit_)


@staff_router.get(
    "/prescriptions/{prescription_id}",
    response_model=StaffPrescriptionDetail,
    summary="One prescription with 5 minute file links (the view is audited)",
)
async def staff_get(
    prescription_id: uuid.UUID, staff: Annotated[Staff, may("pharmacy")], service: PharmacySvc
) -> StaffPrescriptionDetail:
    return await service.staff_get(prescription_id, staff)


@staff_router.post(
    "/prescriptions/{prescription_id}/approve",
    response_model=StaffPrescriptionDetail,
    summary="Approve until a date, for all or some medicines",
)
async def approve(
    prescription_id: uuid.UUID,
    body: ApproveIn,
    staff: Annotated[Staff, may("pharmacy", "approve")],
    service: PharmacySvc,
) -> StaffPrescriptionDetail:
    return await service.approve(prescription_id, body, staff)


@staff_router.post(
    "/prescriptions/{prescription_id}/reject",
    response_model=StaffPrescriptionDetail,
    summary="Reject, with the reason the customer is told",
)
async def reject(
    prescription_id: uuid.UUID,
    body: RejectIn,
    staff: Annotated[Staff, may("pharmacy", "approve")],
    service: PharmacySvc,
) -> StaffPrescriptionDetail:
    return await service.reject(prescription_id, body.reason, staff)
