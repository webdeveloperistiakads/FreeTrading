"""Pydantic request and response models for auth.

Phase: 2
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.modules.users.schemas import BdPhone, MeOut, NewPassword, PersonName

OtpPurpose = Literal["login", "signup", "reset_password"]
Code = Annotated[str, StringConstraints(pattern=r"^\d{6}$")]


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class OtpRequestIn(BaseModel):
    phone: BdPhone
    purpose: OtpPurpose


class OtpRequestOut(BaseModel):
    ok: bool = True
    expires_in_seconds: int
    resend_after_seconds: int


class OtpVerifyIn(BaseModel):
    phone: BdPhone
    code: Code
    purpose: OtpPurpose
    remember_me: bool = True


class OtpVerifyOut(BaseModel):
    """Login: the cookies are set and `user` is filled. Signup: `signup_token` is filled."""

    verified: bool = True
    signup_token: str | None = None
    user: MeOut | None = None


class SignupIn(BaseModel):
    name: PersonName
    phone: BdPhone
    email: EmailStr | None = None
    password: NewPassword | None = None
    marketing_sms: bool = False
    accepted_terms: bool
    signup_token: str = Field(min_length=10, max_length=2000)
    remember_me: bool = True

    @field_validator("accepted_terms")
    @classmethod
    def _must_accept(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must accept the terms to create an account.")
        return value


class LoginIn(BaseModel):
    identifier: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254)
    ]
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    remember_me: bool = True


class AuthOut(BaseModel):
    user: MeOut


class ForgotPasswordIn(BaseModel):
    phone: BdPhone


class ResetPasswordIn(BaseModel):
    phone: BdPhone
    code: Code
    new_password: NewPassword


class GoogleIn(BaseModel):
    id_token: Annotated[str, StringConstraints(min_length=10, max_length=4000)]


class CsrfOut(BaseModel):
    csrf_token: str


class OkOut(BaseModel):
    ok: bool = True


class SessionOut(ModuleSchema):
    id: uuid.UUID
    user_agent: str | None
    ip: str | None
    created_at: datetime
    last_used_at: datetime
    is_current: bool = False
