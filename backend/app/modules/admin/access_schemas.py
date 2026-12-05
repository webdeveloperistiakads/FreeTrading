"""Request and response models of Access and security.

Phase: admin 3
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.modules.admin.staff_schemas import In, Reason, SessionSettings, Typed

CHANGE_CONFIRMATION = "CHANGE PATH"
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]


class LockoutRules(BaseModel):
    failed_tries: int
    locked_minutes: int
    text: str


class SessionBounds(BaseModel):
    idle_minutes_min: int
    idle_minutes_max: int
    absolute_hours_min: int
    absolute_hours_max: int


class AllowListEntryOut(BaseModel):
    id: uuid.UUID
    address: str
    label: str
    added_at: datetime
    covers_you: bool


class AllowListOut(BaseModel):
    enabled: bool
    entries: list[AllowListEntryOut]
    your_address: str | None
    warning: str


class SignInAttemptOut(BaseModel):
    at: datetime
    account: str
    step: str
    result: str
    ip_area: str | None
    device: str | None


class AccessOut(BaseModel):
    link_masked: str
    link_changed_at: datetime | None
    link_changed_by: str | None
    link_changes_left_today: int
    two_factor_required: Literal[True] = True
    lockout: LockoutRules
    sessions: SessionSettings
    session_bounds: SessionBounds
    allow_list: AllowListOut
    active_sessions: int
    recent_sign_ins: list[SignInAttemptOut]


class LinkOut(BaseModel):
    """The whole private address. Given in this answer only."""

    link: str


class ChangePathIn(In):
    reason: Reason
    confirm: Typed  # CHANGE PATH


class AllowListSwitchIn(In):
    enabled: bool
    reason: Reason


class AllowListAddIn(In):
    address: Address
    label: Label = ""
    reason: Reason


class AllowListRemoveIn(In):
    reason: Reason
