"""Pydantic request and response models for support.

Phase: 7
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints

from app.modules.users.schemas import BdPhone

TicketStatus = Literal["open", "waiting_customer", "resolved", "closed"]
ReplyBy = Literal["call", "sms", "email"]
ATTACHMENT_MAX_BYTES = 5 * 1024 * 1024

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Topic = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=3000)]
Reply = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=3000)]
Key = Annotated[str, StringConstraints(min_length=10, max_length=255)]


class AttachmentIn(BaseModel):
    content_type: Literal["image/jpeg", "image/png"]
    size_bytes: int = Field(gt=0, le=ATTACHMENT_MAX_BYTES)


class TicketIn(BaseModel):
    name: Name
    phone: BdPhone
    email: EmailStr | None = None
    topic: Topic
    order_number: str | None = Field(default=None, max_length=28)
    message: Message
    reply_by: ReplyBy = "sms"
    # Logged in people only.
    attachment_keys: list[Key] = Field(default_factory=list, max_length=3)
    # Honeypot: a hidden field that people leave empty.
    website: str = Field(default="", max_length=200)


class TicketCreated(BaseModel):
    number: str


class MessageIn(BaseModel):
    body: Reply
    attachment_keys: list[Key] = Field(default_factory=list, max_length=3)


class StaffMessageIn(BaseModel):
    body: Reply


class MessageOut(BaseModel):
    id: uuid.UUID
    author_type: Literal["customer", "staff"]
    author_name: str
    body: str
    # 5 minute links.
    attachment_urls: list[str]
    created_at: datetime


class TicketOut(BaseModel):
    number: str
    topic: str
    order_number: str | None
    status: TicketStatus
    message: str
    created_at: datetime
    updated_at: datetime


class TicketThread(BaseModel):
    ticket: TicketOut
    messages: list[MessageOut]


class StaffTicketOut(TicketOut):
    name: str
    phone: str
    email: str | None
    reply_by: ReplyBy
    registered: bool
    assigned_to: uuid.UUID | None
    assigned_name: str | None


class StaffTicketThread(BaseModel):
    ticket: StaffTicketOut
    messages: list[MessageOut]


class AssignIn(BaseModel):
    # None: nobody.
    assignee_id: uuid.UUID | None


class StatusIn(BaseModel):
    status: TicketStatus


class StaffMember(BaseModel):
    id: uuid.UUID
    name: str
