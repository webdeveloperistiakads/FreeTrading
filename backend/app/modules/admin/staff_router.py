"""Staff sign in and invites, under /staff. Public by nature, so every call is rate limited and
answered carefully (staff_auth_service.py).

Phase: admin 2
"""

import secrets
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Header, Request, Response
from fastapi.responses import HTMLResponse

from app.api.deps import HalfSignedIn
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    STAFF_COOKIE,
    STAFF_CSRF_COOKIE,
    clear_staff_cookie,
    new_csrf_token,
    set_staff_cookie,
    set_staff_csrf_cookie,
    staff_cookie_paths,
)
from app.modules.admin.staff_dependencies import Caller, StaffSignIn
from app.modules.admin.staff_schemas import (
    CodeIn,
    EnrolConfirmIn,
    EnrolOut,
    InviteAcceptIn,
    InviteAcceptOut,
    InviteCheckOut,
    Ok,
    SignedInOut,
    SignInIn,
    SignInOut,
)

router = APIRouter()
_PAGE = Path(__file__).parent / "temporary_invite.html"


def give_cookie(request: Request, response: Response, token: str) -> None:
    paths = staff_cookie_paths(request)
    set_staff_cookie(response, token, paths)
    # always written again: the one the browser has may be on one of the two addresses only
    csrf = request.cookies.get(STAFF_CSRF_COOKIE) or new_csrf_token()
    set_staff_csrf_cookie(response, csrf, paths)


@router.post("/auth/sign-in", response_model=SignInOut, summary="Step 1: email or phone, password")
async def sign_in(
    body: SignInIn, request: Request, response: Response, service: StaffSignIn, client: Caller
) -> SignInOut:
    step, token = await service.sign_in(body.identifier, body.password, client)
    give_cookie(request, response, token)
    return SignInOut.model_validate({"next": step})


@router.post(
    "/auth/code", response_model=SignedInOut, summary="Step 2: authenticator or recovery code"
)
async def second_step(
    body: CodeIn,
    request: Request,
    response: Response,
    half: HalfSignedIn,
    service: StaffSignIn,
    client: Caller,
) -> SignedInOut:
    token = await service.second_step(half, body.code, body.recovery_code, client)
    give_cookie(request, response, token)
    return SignedInOut()


@router.post(
    "/auth/enrol/start", response_model=EnrolOut, summary="Set up the authenticator app: shown once"
)
async def enrol_start(half: HalfSignedIn, service: StaffSignIn) -> EnrolOut:
    return await service.enrol_start(half)


@router.post(
    "/auth/enrol/confirm",
    response_model=SignedInOut,
    summary="The first code finishes the setup: recovery codes, shown once",
)
async def enrol_confirm(
    body: EnrolConfirmIn,
    request: Request,
    response: Response,
    half: HalfSignedIn,
    service: StaffSignIn,
    client: Caller,
) -> SignedInOut:
    token, codes = await service.enrol_confirm(half, body.code, client)
    give_cookie(request, response, token)
    return SignedInOut(recovery_codes=codes)


@router.post("/auth/sign-out", response_model=Ok, summary="Sign out of the staff area")
async def sign_out(
    request: Request, response: Response, service: StaffSignIn, client: Caller
) -> Ok:
    await service.sign_out(request.cookies.get(STAFF_COOKIE), client)
    clear_staff_cookie(response, staff_cookie_paths(request))
    return Ok()


@router.get("/invite/check", response_model=InviteCheckOut, summary="Does the invite still work?")
async def invite_check(
    token: Annotated[str, Header(alias="X-Invite-Token", min_length=20, max_length=100)],
    service: StaffSignIn,
    client: Caller,
) -> InviteCheckOut:
    return InviteCheckOut(valid=await service.invite_valid(token, client))


@router.post(
    "/invite/accept",
    response_model=InviteAcceptOut,
    summary="Choose a password and set up two-factor",
)
async def invite_accept(
    body: InviteAcceptIn,
    request: Request,
    response: Response,
    service: StaffSignIn,
    client: Caller,
) -> InviteAcceptOut:
    result, token = await service.accept_invite(body.token, body.password, body.code, client)
    if token:
        give_cookie(request, response, token)
    return result


@router.get(
    "/invite/page",
    response_class=HTMLResponse,
    summary="TEMPORARY plain page to try an invite (development only)",
)
async def invite_page(request: Request) -> HTMLResponse:
    if get_settings().ENV != "development":
        raise AppError("not_found", "Not Found", 404)
    nonce = secrets.token_urlsafe(16)
    # the gate puts this policy on the answer instead of the one for JSON
    request.state.admin_csp = (
        f"default-src 'none'; script-src 'nonce-{nonce}'; connect-src 'self'; img-src data:; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )
    page = _PAGE.read_text(encoding="utf-8").replace("<script>", f'<script nonce="{nonce}">')
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})
