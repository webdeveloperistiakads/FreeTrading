"""Staff endpoints for support tickets (support and admin).

Phase: 7
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import may
from app.core.pagination import CursorPage
from app.modules.admin.schemas import Staff
from app.modules.support.dependencies import SupportSvc
from app.modules.support.schemas import (
    AssignIn,
    StaffMember,
    StaffMessageIn,
    StaffTicketOut,
    StaffTicketThread,
    StatusIn,
    TicketStatus,
)

router = APIRouter()

Size = Annotated[int, Query(alias="limit", ge=1, le=100)]


@router.get("/tickets", response_model=CursorPage[StaffTicketOut], summary="All tickets")
async def tickets(
    staff: Annotated[Staff, may("support")],
    service: SupportSvc,
    status: TicketStatus | None = None,
    assigned_to: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=60)] = None,
    cursor: str | None = None,
    size: Size = 20,
) -> CursorPage[StaffTicketOut]:
    return await service.staff_list(status, assigned_to, q, cursor, size)


@router.get(
    "/ticket-staff", response_model=list[StaffMember], summary="Who a ticket can be given to"
)
async def staff_members(
    staff: Annotated[Staff, may("support")], service: SupportSvc
) -> list[StaffMember]:
    return await service.staff_members()


@router.get("/tickets/{number}", response_model=StaffTicketThread, summary="One ticket")
async def ticket(
    number: str, staff: Annotated[Staff, may("support")], service: SupportSvc
) -> StaffTicketThread:
    return await service.staff_thread(number)


@router.post(
    "/tickets/{number}/reply",
    response_model=StaffTicketThread,
    summary="Reply (the customer gets an SMS or email)",
)
async def reply(
    number: str,
    body: StaffMessageIn,
    staff: Annotated[Staff, may("support", "edit")],
    service: SupportSvc,
) -> StaffTicketThread:
    return await service.staff_reply(number, body.body, staff)


@router.post("/tickets/{number}/assign", response_model=StaffTicketThread, summary="Assign")
async def assign(
    number: str,
    body: AssignIn,
    staff: Annotated[Staff, may("support", "edit")],
    service: SupportSvc,
) -> StaffTicketThread:
    return await service.assign(number, body.assignee_id, staff)


@router.post("/tickets/{number}/status", response_model=StaffTicketThread, summary="Set status")
async def status(
    number: str,
    body: StatusIn,
    staff: Annotated[Staff, may("support", "edit")],
    service: SupportSvc,
) -> StaffTicketThread:
    return await service.set_status(number, body.status, staff)
