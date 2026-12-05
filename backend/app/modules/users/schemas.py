"""Pydantic request and response models for users.

Phase: 2
"""

import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

from app.core.permissions import Role
from app.core.phone import normalize_phone

ThemePref = Literal["light", "dark", "system"]
DeliveryZone = Literal["inside_dhaka", "outside_dhaka"]


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def validate_person_name(value: str) -> str:
    """2 to 60 characters, letters of any language plus spaces, dots, hyphens and apostrophes."""
    name = " ".join(value.split())
    letters = 0
    for ch in name:
        category = unicodedata.category(ch)
        if category[0] == "L":
            letters += 1
        elif category[0] != "M" and ch not in " .'-":  # M = vowel signs, as in Bangla
            raise ValueError("Use letters only in the name.")
    if letters < 2 or len(name) > 60:
        raise ValueError("The name must be 2 to 60 letters.")
    return name


def validate_bd_phone(value: str) -> str:
    phone = normalize_phone(value)
    if phone is None:
        raise ValueError("Enter a Bangladesh mobile number, for example 01712345678.")
    return phone


PersonName = Annotated[str, AfterValidator(validate_person_name)]
BdPhone = Annotated[str, AfterValidator(validate_bd_phone)]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]


@dataclass(frozen=True)
class CurrentUser:
    """Who is making the request. Built from the access cookie by app/api/deps.py."""

    id: uuid.UUID
    name: str
    phone: str | None
    email: str | None
    roles: frozenset[str]
    session_id: uuid.UUID

    def has_role(self, *roles: Role | str) -> bool:
        return any(str(role) in self.roles for role in roles)


class MeOut(ModuleSchema):
    id: uuid.UUID
    name: str
    phone: str | None
    email: str | None
    phone_verified: bool
    marketing_sms: bool
    theme_pref: ThemePref
    roles: list[str]
    has_password: bool
    created_at: datetime


class UpdateMeIn(BaseModel):
    name: PersonName | None = None
    email: EmailStr | None = None
    marketing_sms: bool | None = None


class PreferencesIn(BaseModel):
    theme_pref: ThemePref


class ChangePasswordIn(BaseModel):
    current_password: str | None = Field(default=None, max_length=128)
    new_password: NewPassword


class AddressIn(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    recipient_name: PersonName
    phone: BdPhone
    division_id: uuid.UUID
    district_id: uuid.UUID
    upazila_id: uuid.UUID | None = None
    area: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    address_line: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=255)
    ]
    is_default: bool = False


class AddressUpdateIn(BaseModel):
    label: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None
    ) = None
    recipient_name: PersonName | None = None
    phone: BdPhone | None = None
    division_id: uuid.UUID | None = None
    district_id: uuid.UUID | None = None
    upazila_id: uuid.UUID | None = None
    area: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None
    ) = None
    address_line: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=255)]
        | None
    ) = None


class AddressOut(ModuleSchema):
    id: uuid.UUID
    label: str
    recipient_name: str
    phone: str
    division_id: uuid.UUID
    district_id: uuid.UUID
    upazila_id: uuid.UUID | None
    area: str
    address_line: str
    is_default: bool
    delivery_zone: DeliveryZone


# Seller roles come and go with shop membership, so an admin cannot set them by hand.
AssignableRole = Literal["customer", "support", "admin", "pharmacist", "operations", "finance"]


class AdminUserRow(BaseModel):
    id: uuid.UUID
    name: str
    phone: str | None
    email: str | None
    roles: list[str]
    status: str
    created_at: datetime
    last_login_at: datetime | None


class AdminUserDetail(AdminUserRow):
    phone_verified: bool
    active_sessions: int


class RolesIn(BaseModel):
    roles: list[AssignableRole] = Field(max_length=4)
