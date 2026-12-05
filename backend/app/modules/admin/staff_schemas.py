"""Request and response models of staff sign in, sessions, invites and the team.

Phase: admin 2
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.modules.admin.schemas import AuditLogOut
from app.modules.users.schemas import BdPhone, PersonName

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]
Typed = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=254)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
Token = Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=100)]
Secret = Annotated[str, StringConstraints(min_length=1, max_length=200)]
StaffRoleName = Literal["co_admin", "operations", "finance", "support", "pharmacist"]
LevelName = Literal["view", "edit", "approve", "none"]


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Ok(BaseModel):
    ok: bool = True


# ------------------------------------------------------------------ sign in
class SignInIn(In):
    identifier: Typed
    password: Secret


class SignInOut(BaseModel):
    next: Literal["code", "enrol"]


class CodeIn(In):
    """The six digits of the authenticator app, or one recovery code."""

    code: Code | None = None
    recovery_code: Code | None = None


class SignedInOut(BaseModel):
    signed_in: bool = True
    recovery_codes: list[str] | None = None  # shown this once


class EnrolOut(BaseModel):
    secret: str
    otpauth_uri: str
    qr_image: str


class EnrolConfirmIn(In):
    code: Code


class StepUpOut(BaseModel):
    valid_until: datetime


class InviteCheckOut(BaseModel):
    valid: bool


class InviteAcceptIn(In):
    """First without `code`: the password is checked and the authenticator setup is shown.
    Then the same again with the six digits."""

    token: Token
    password: Secret
    code: Code | None = None


class InviteAcceptOut(BaseModel):
    complete: bool
    setup: EnrolOut | None = None
    recovery_codes: list[str] | None = None


# ------------------------------------------------------------------ sessions
class SessionRow(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    device: str | None
    ip_area: str | None
    signed_in_at: datetime
    last_seen_at: datetime
    ends_at: datetime
    current: bool


class EndAllIn(In):
    """Own sessions by default; the owner may name one person or everyone."""

    staff_id: uuid.UUID | None = None
    everyone: bool = False


class EndedOut(BaseModel):
    ended: int


class SessionSettings(BaseModel):
    idle_minutes: int
    absolute_hours: int


class SessionSettingsIn(In):
    idle_minutes: int = Field(ge=10, le=120)
    absolute_hours: int = Field(ge=1, le=24)
    reason: Reason


# ------------------------------------------------------------------ team
class LastSignIn(BaseModel):
    at: datetime
    device: str | None
    ip_area: str | None


class StaffMemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    email: str | None
    phone_masked: str | None
    role: str
    status: str
    owner: bool
    two_factor: bool
    last_sign_in: LastSignIn | None
    created_by: str | None
    created_at: datetime


class StaffMemberDetail(StaffMemberOut):
    permissions: dict[str, str]
    overrides: dict[str, str]
    sessions: list[SessionRow]
    activity: list[AuditLogOut]


class NewStaffIn(In):
    name: PersonName
    email: EmailStr
    phone: BdPhone
    role: str  # "owner" is refused by the service with a plain message
    overrides: dict[str, str] = Field(default_factory=dict, max_length=40)


class InvitedOut(BaseModel):
    member: StaffMemberOut
    invite_link: str | None  # only on a development machine


class StaffReasonIn(In):
    reason: Reason


class ConfirmedIn(StaffReasonIn):
    confirm: Typed  # the person's work email, typed out


class RoleChangeIn(StaffReasonIn):
    role: str
    overrides: dict[str, str] = Field(default_factory=dict, max_length=40)


class TransferConfirmIn(StaffReasonIn):
    email: Typed  # of the new owner, typed out
    code: Code
