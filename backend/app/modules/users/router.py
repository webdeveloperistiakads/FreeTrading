"""HTTP endpoints only for users (mounted at /me): read request, call service, return schema.

Phase: 2
"""

import uuid

from fastapi import APIRouter, Response

from app.api.deps import CurrentUserDep
from app.core.security import clear_auth_cookies
from app.modules.auth.dependencies import AuthSvc
from app.modules.auth.schemas import OkOut, SessionOut
from app.modules.users.dependencies import UsersSvc
from app.modules.users.schemas import (
    AddressIn,
    AddressOut,
    AddressUpdateIn,
    ChangePasswordIn,
    MeOut,
    PreferencesIn,
    UpdateMeIn,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.
# No database code here. Everything needs a login.


@router.get("", response_model=MeOut, summary="Who am I")
async def get_me(user: CurrentUserDep, users: UsersSvc) -> MeOut:
    return users.me_out(await users.require_user(user.id))


@router.patch("", response_model=MeOut, summary="Change my name, email or SMS offers")
async def update_me(body: UpdateMeIn, user: CurrentUserDep, users: UsersSvc) -> MeOut:
    row = await users.require_user(user.id)
    changes = body.model_dump(exclude_unset=True)
    return users.me_out(await users.update_me(row, **changes))


@router.patch("/preferences", response_model=MeOut, summary="Save the theme (light, dark, system)")
async def update_preferences(body: PreferencesIn, user: CurrentUserDep, users: UsersSvc) -> MeOut:
    row = await users.require_user(user.id)
    return users.me_out(await users.set_theme(row, body.theme_pref))


@router.post("/password", response_model=OkOut, summary="Change or set my password")
async def change_password(
    body: ChangePasswordIn, user: CurrentUserDep, users: UsersSvc, auth: AuthSvc
) -> OkOut:
    row = await users.require_user(user.id)
    await users.change_password(row, body.current_password, body.new_password)
    await auth.revoke_other_sessions(user.id, user.session_id, "password_changed")
    return OkOut()


@router.get("/addresses", response_model=list[AddressOut], summary="My saved addresses")
async def list_addresses(user: CurrentUserDep, users: UsersSvc) -> list[AddressOut]:
    return await users.list_addresses(user.id)


@router.post("/addresses", response_model=AddressOut, status_code=201, summary="Save an address")
async def add_address(body: AddressIn, user: CurrentUserDep, users: UsersSvc) -> AddressOut:
    return await users.add_address(user.id, body)


@router.patch("/addresses/{address_id}", response_model=AddressOut, summary="Edit an address")
async def update_address(
    address_id: uuid.UUID, body: AddressUpdateIn, user: CurrentUserDep, users: UsersSvc
) -> AddressOut:
    return await users.update_address(user.id, address_id, body)


@router.delete("/addresses/{address_id}", status_code=204, summary="Delete an address")
async def delete_address(address_id: uuid.UUID, user: CurrentUserDep, users: UsersSvc) -> Response:
    await users.delete_address(user.id, address_id)
    return Response(status_code=204)


@router.post(
    "/addresses/{address_id}/default", response_model=AddressOut, summary="Make this the default"
)
async def make_default_address(
    address_id: uuid.UUID, user: CurrentUserDep, users: UsersSvc
) -> AddressOut:
    return await users.set_default_address(user.id, address_id)


@router.get("/sessions", response_model=list[SessionOut], summary="Devices I am logged in on")
async def list_sessions(user: CurrentUserDep, auth: AuthSvc) -> list[SessionOut]:
    return await auth.list_sessions(user.id, user.session_id)


@router.delete("/sessions/{session_id}", status_code=204, summary="Log out one device")
async def revoke_session(
    session_id: uuid.UUID, user: CurrentUserDep, auth: AuthSvc, response: Response
) -> Response:
    await auth.revoke_session(user.id, session_id)
    result = Response(status_code=204)
    if session_id == user.session_id:  # logging out this very device
        clear_auth_cookies(result)
    return result
