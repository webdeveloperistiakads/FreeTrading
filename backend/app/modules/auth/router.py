"""HTTP endpoints only for auth: read request, call service, return schema.

Phase: 2

All of these are public and rate limited (the limits live in AuthService). The login cookies are
set here, because cookies belong to the HTTP layer.
"""

from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from app.api.deps import CurrentUserDep
from app.core.errors import error_response
from app.core.rate_limit import client_ip
from app.core.security import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    clear_auth_cookies,
    new_csrf_token,
    set_auth_cookies,
    set_csrf_cookie,
)
from app.modules.auth.dependencies import AuthSvc, GoogleSvc
from app.modules.auth.exceptions import NotLoggedIn
from app.modules.auth.schemas import (
    AuthOut,
    CsrfOut,
    ForgotPasswordIn,
    GoogleIn,
    LoginIn,
    OkOut,
    OtpRequestIn,
    OtpRequestOut,
    OtpVerifyIn,
    OtpVerifyOut,
    ResetPasswordIn,
    SignupIn,
)
from app.modules.auth.service import (
    OTP_EXPIRES_IN_SECONDS,
    OTP_RESEND_SECONDS,
    IssuedSession,
    RefreshFailure,
)
from app.modules.users.service import UsersService

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.
# No database code here.


def _login(response: Response, issued: IssuedSession) -> AuthOut:
    set_auth_cookies(
        response,
        issued.access_token,
        issued.refresh_token,
        issued.csrf_token,
        remember_me=issued.remember_me,
    )
    return AuthOut(user=UsersService.me_out(issued.user))


def _agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.post("/otp/request", response_model=OtpRequestOut, summary="Text a six digit code")
async def otp_request(body: OtpRequestIn, request: Request, auth: AuthSvc) -> OtpRequestOut:
    await auth.request_otp(body.phone, body.purpose, client_ip(request))
    return OtpRequestOut(
        expires_in_seconds=OTP_EXPIRES_IN_SECONDS, resend_after_seconds=OTP_RESEND_SECONDS
    )


@router.post(
    "/otp/verify",
    response_model=OtpVerifyOut,
    summary="Check the code: logs in (login) or returns a signup_token (signup)",
)
async def otp_verify(
    body: OtpVerifyIn, request: Request, response: Response, auth: AuthSvc
) -> OtpVerifyOut:
    result = await auth.verify_otp(
        body.phone,
        body.code,
        body.purpose,
        ip=client_ip(request),
        user_agent=_agent(request),
        remember_me=body.remember_me,
    )
    if result.session is not None:
        return OtpVerifyOut(user=_login(response, result.session).user)
    return OtpVerifyOut(signup_token=result.signup_token)


@router.post(
    "/signup", response_model=AuthOut, status_code=201, summary="Create a customer account"
)
async def signup(body: SignupIn, request: Request, response: Response, auth: AuthSvc) -> AuthOut:
    issued = await auth.signup(
        name=body.name,
        phone=body.phone,
        email=body.email,
        password=body.password,
        marketing_sms=body.marketing_sms,
        signup_token=body.signup_token,
        remember_me=body.remember_me,
        ip=client_ip(request),
        user_agent=_agent(request),
    )
    return _login(response, issued)


@router.post("/login", response_model=AuthOut, summary="Log in with phone or email and password")
async def login(body: LoginIn, request: Request, response: Response, auth: AuthSvc) -> AuthOut:
    issued = await auth.login(
        body.identifier,
        body.password,
        remember_me=body.remember_me,
        ip=client_ip(request),
        user_agent=_agent(request),
    )
    return _login(response, issued)


def _refresh_failed(request: Request, failure: RefreshFailure | None) -> JSONResponse:
    if failure is RefreshFailure.RACE:  # another tab just refreshed: keep its new cookies
        return error_response(
            request, 409, "refresh_in_progress", "Your session was just refreshed. Try again."
        )
    if failure is RefreshFailure.BLOCKED:
        response = error_response(
            request, 403, "account_blocked", "This account is blocked. Please contact support."
        )
    elif failure is RefreshFailure.REUSED:
        response = error_response(
            request,
            401,
            "session_revoked",
            "For your safety you were logged out on all devices. Please log in again.",
        )
    else:
        response = error_response(
            request, 401, "session_expired", "Your session has ended. Please log in again."
        )
    clear_auth_cookies(response)
    return response


@router.post(
    "/refresh",
    response_model=AuthOut,
    summary="Rotate the refresh cookie. An old refresh token coming back logs out every device",
)
async def refresh(request: Request, response: Response, auth: AuthSvc) -> Any:
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise NotLoggedIn
    result = await auth.refresh(token, ip=client_ip(request), user_agent=_agent(request))
    if result.session is None:
        return _refresh_failed(request, result.failure)
    return _login(response, result.session)


@router.post("/logout", response_model=OkOut, summary="Log out this device")
async def logout(request: Request, response: Response, auth: AuthSvc) -> OkOut:
    await auth.logout(
        refresh_token=request.cookies.get(REFRESH_COOKIE),
        access_token=request.cookies.get(ACCESS_COOKIE),
    )
    clear_auth_cookies(response)
    return OkOut()


@router.post("/logout-all", response_model=OkOut, summary="Log out every device")
async def logout_all(user: CurrentUserDep, response: Response, auth: AuthSvc) -> OkOut:
    await auth.logout_all(user.id)
    clear_auth_cookies(response)
    return OkOut()


@router.post("/password/forgot", response_model=OtpRequestOut, summary="Text a reset code")
async def password_forgot(body: ForgotPasswordIn, request: Request, auth: AuthSvc) -> OtpRequestOut:
    await auth.forgot_password(body.phone, client_ip(request))
    return OtpRequestOut(
        expires_in_seconds=OTP_EXPIRES_IN_SECONDS, resend_after_seconds=OTP_RESEND_SECONDS
    )


@router.post(
    "/password/reset",
    response_model=AuthOut,
    summary="Set a new password with the code. Logs in and ends all other sessions",
)
async def password_reset(
    body: ResetPasswordIn, request: Request, response: Response, auth: AuthSvc
) -> AuthOut:
    issued = await auth.reset_password(
        body.phone,
        body.code,
        body.new_password,
        ip=client_ip(request),
        user_agent=_agent(request),
    )
    return _login(response, issued)


@router.post("/google", response_model=AuthOut, summary="Sign in with Google (GOOGLE_ENABLED)")
async def google(
    body: GoogleIn, request: Request, response: Response, auth: AuthSvc, verifier: GoogleSvc
) -> AuthOut:
    issued = await auth.google_login(
        body.id_token, verifier, ip=client_ip(request), user_agent=_agent(request)
    )
    return _login(response, issued)


@router.get("/csrf", response_model=CsrfOut, summary="Get a fresh CSRF cookie and token")
async def csrf(response: Response) -> CsrfOut:
    token = new_csrf_token()
    set_csrf_cookie(response, token)
    return CsrfOut(csrf_token=token)
