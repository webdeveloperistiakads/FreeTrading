"""HTTP endpoints only for support: read request, call service, return schema.

Phase: 7

  POST /support/tickets   public (the Contact form): 5 per hour from one address, honeypot field
  the rest                the logged in person's own tickets
Staff endpoints are in admin_router.py.
"""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.deps import CurrentUserDep, OptionalUser
from app.core.pagination import CursorPage
from app.core.private_files import FileLink
from app.core.rate_limit import client_ip, limit
from app.modules.support.dependencies import SupportSvc
from app.modules.support.schemas import (
    AttachmentIn,
    MessageIn,
    TicketCreated,
    TicketIn,
    TicketOut,
    TicketThread,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


@router.post(
    "/upload-url", response_model=FileLink, summary="A signed link for one photo (logged in)"
)
async def upload_url(body: AttachmentIn, user: CurrentUserDep, service: SupportSvc) -> FileLink:
    await limit(f"ticket-upload:{user.id}", 20, 60 * 60)
    return await service.upload_url(user.id, body)


@router.post("/tickets", response_model=TicketCreated, status_code=201, summary="Contact us")
async def open_ticket(
    body: TicketIn, request: Request, user: OptionalUser, service: SupportSvc
) -> TicketCreated:
    await limit(f"ticket:{client_ip(request)}", 5, 60 * 60)
    return await service.open_ticket(user.id if user else None, body)


@router.get("/tickets", response_model=CursorPage[TicketOut], summary="My tickets")
async def mine(
    user: CurrentUserDep,
    service: SupportSvc,
    cursor: str | None = None,
    size: Annotated[int, Query(alias="limit", ge=1, le=100)] = 20,
) -> CursorPage[TicketOut]:
    return await service.mine(user.id, cursor, size)


@router.get("/tickets/{number}/messages", response_model=TicketThread, summary="One of my tickets")
async def thread(number: str, user: CurrentUserDep, service: SupportSvc) -> TicketThread:
    return await service.thread(user.id, number)


@router.post("/tickets/{number}/messages", response_model=TicketThread, summary="Answer")
async def reply(
    number: str, body: MessageIn, user: CurrentUserDep, service: SupportSvc
) -> TicketThread:
    await limit(f"ticket-reply:{user.id}", 30, 60 * 60)
    return await service.customer_reply(user.id, number, body)
