"""The team, sessions, session limits and step-up, under /admin.

Phase: admin 2
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.api.deps import Access, AnyStaff, StaffNow, may
from app.core.pagination import CursorPage
from app.core.staff_permissions import StaffRole
from app.modules.admin.exceptions import OwnerOnly
from app.modules.admin.schemas import Staff
from app.modules.admin.staff_dependencies import Caller, StaffSignIn, Team
from app.modules.admin.staff_router import give_cookie
from app.modules.admin.staff_schemas import (
    ConfirmedIn,
    EndAllIn,
    EndedOut,
    EnrolConfirmIn,
    InvitedOut,
    NewStaffIn,
    Ok,
    RoleChangeIn,
    SessionRow,
    SessionSettings,
    SessionSettingsIn,
    StaffMemberDetail,
    StaffMemberOut,
    StaffReasonIn,
    StepUpOut,
    TransferConfirmIn,
)

router = APIRouter()

TeamView = Annotated[Staff, may("team")]
TeamAct = Annotated[Staff, may("team", "approve", step_up=True)]
Limit = Annotated[int, Query(ge=1, le=100)]


def _is_owner(access: Access) -> bool:
    return access is not None and access.role is StaffRole.OWNER


# ------------------------------------------------------------------ the team (owner only)
@router.get("/team", response_model=CursorPage[StaffMemberOut], summary="Everybody on the team")
async def team_list(
    staff: TeamView,
    team: Team,
    role: Annotated[str | None, Query(max_length=20)] = None,
    status: Annotated[str | None, Query(pattern="^(invited|active|disabled)$")] = None,
    search: Annotated[str | None, Query(max_length=80)] = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[StaffMemberOut]:
    return await team.team(
        staff, role=role, status=status, search=search, cursor=cursor, limit=limit
    )


@router.post(
    "/team", response_model=InvitedOut, status_code=201, summary="Create staff and invite them"
)
async def team_create(body: NewStaffIn, staff: TeamAct, team: Team) -> InvitedOut:
    return await team.create(staff, body)


@router.post("/team/transfer/start", response_model=Ok, summary="Send the owner a transfer code")
async def transfer_start(body: StaffReasonIn, staff: TeamAct, now: StaffNow, team: Team) -> Ok:
    await team.transfer_start(staff, now.session.id, body.reason)
    return Ok()


@router.post(
    "/team/transfer/confirm", response_model=StaffMemberOut, summary="Hand the ownership over"
)
async def transfer_confirm(
    body: TransferConfirmIn, staff: TeamAct, now: StaffNow, team: Team
) -> StaffMemberOut:
    return await team.transfer(staff, now.session.id, body.email, body.code, body.reason)


@router.get("/team/{staff_id}", response_model=StaffMemberDetail, summary="One member of staff")
async def team_member(
    staff_id: uuid.UUID, staff: TeamView, now: StaffNow, team: Team
) -> StaffMemberDetail:
    return await team.member(staff, staff_id, now.session.id)


@router.post("/team/{staff_id}/disable", response_model=StaffMemberOut, summary="Switch off")
async def team_disable(
    staff_id: uuid.UUID, body: ConfirmedIn, staff: TeamAct, team: Team
) -> StaffMemberOut:
    return await team.disable(staff, staff_id, body.reason, body.confirm)


@router.post("/team/{staff_id}/enable", response_model=StaffMemberOut, summary="Switch on again")
async def team_enable(
    staff_id: uuid.UUID, body: StaffReasonIn, staff: TeamAct, team: Team
) -> StaffMemberOut:
    return await team.enable(staff, staff_id, body.reason)


@router.post("/team/{staff_id}/delete", response_model=Ok, summary="Delete (soft)")
async def team_delete(staff_id: uuid.UUID, body: ConfirmedIn, staff: TeamAct, team: Team) -> Ok:
    await team.delete(staff, staff_id, body.reason, body.confirm)
    return Ok()


@router.post(
    "/team/{staff_id}/reset-2fa",
    response_model=StaffMemberOut,
    summary="Make them set 2FA up again",
)
async def team_reset(
    staff_id: uuid.UUID, body: StaffReasonIn, staff: TeamAct, team: Team
) -> StaffMemberOut:
    return await team.reset_two_factor(staff, staff_id, body.reason)


@router.post("/team/{staff_id}/sign-out", response_model=EndedOut, summary="End every session")
async def team_sign_out(
    staff_id: uuid.UUID, body: StaffReasonIn, staff: TeamAct, team: Team
) -> EndedOut:
    return EndedOut(ended=await team.sign_out(staff, staff_id, body.reason))


@router.post("/team/{staff_id}/role", response_model=StaffMemberOut, summary="Role and permissions")
async def team_role(
    staff_id: uuid.UUID, body: RoleChangeIn, staff: TeamAct, team: Team
) -> StaffMemberOut:
    return await team.change_role(staff, staff_id, body.role, body.overrides, body.reason)


@router.post(
    "/team/{staff_id}/resend-invite", response_model=InvitedOut, summary="A new invite link"
)
async def team_resend(
    staff_id: uuid.UUID, body: StaffReasonIn, staff: TeamAct, team: Team
) -> InvitedOut:
    return await team.resend(staff, staff_id, body.reason)


# ------------------------------------------------------------------ sessions
@router.get(
    "/sessions", response_model=list[SessionRow], summary="Mine; the owner sees everybody's"
)
async def sessions(
    staff: AnyStaff, now: StaffNow, access: Access, service: StaffSignIn, mine: bool = False
) -> list[SessionRow]:
    only_mine = mine or not _is_owner(access)
    return await service.sessions(now.session.id, staff.user_id if only_mine else None)


@router.post("/sessions/end-all", response_model=EndedOut, summary="End many sessions at once")
async def sessions_end_all(
    body: EndAllIn, staff: AnyStaff, access: Access, service: StaffSignIn
) -> EndedOut:
    if (body.everyone or body.staff_id) and not _is_owner(access):
        raise OwnerOnly
    if body.everyone:
        return EndedOut(ended=await service.end_all(staff, None))
    user_id = await service.user_of(body.staff_id) if body.staff_id else staff.user_id
    return EndedOut(ended=await service.end_all(staff, user_id))


@router.post("/sessions/{session_id}/end", response_model=Ok, summary="End one session")
async def session_end(session_id: uuid.UUID, staff: AnyStaff, service: StaffSignIn) -> Ok:
    await service.end_session(staff, session_id)
    return Ok()


@router.get("/settings/sessions", response_model=SessionSettings, summary="Session limits")
async def session_settings(
    staff: Annotated[Staff, may("settings")], service: StaffSignIn
) -> SessionSettings:
    return await service.session_settings()


@router.put(
    "/settings/sessions", response_model=SessionSettings, summary="Change them (owner only)"
)
async def change_session_settings(
    body: SessionSettingsIn,
    staff: Annotated[Staff, may("settings", "approve", step_up=True)],
    access: Access,
    service: StaffSignIn,
) -> SessionSettings:
    if not _is_owner(access):
        raise OwnerOnly
    return await service.change_session_settings(staff, body)


# ------------------------------------------------------------------ step-up
@router.post(
    "/step-up", response_model=StepUpOut, summary="Prove it is still you with a two-factor code"
)
async def step_up(
    body: EnrolConfirmIn,
    request: Request,
    response: Response,
    staff: AnyStaff,
    now: StaffNow,
    service: StaffSignIn,
    client: Caller,
) -> StepUpOut:
    token, until = await service.step_up(now.session, body.code, client)
    give_cookie(request, response, token)
    return StepUpOut(valid_until=until)
