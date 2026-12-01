from fastapi import APIRouter, Depends, Request, Response

from app.api.security import (
    CSRF_COOKIE, ENROLLMENT_COOKIE, SESSION_COOKIE, auth_service, clear_cookie, clear_guest_cookie,
    client_ip, credentials, csrf_for, get_cookie, set_account_cookie, set_cookie, verify_csrf,
)
from app.models.auth import (
    Accepted, Account, AccountPaths, ChangePassword, CsrfToken, EmailAddress, Login, Name, Register,
    ResetPassword, VerifyCode,
)
from app.models.learning import ErrorEnvelope
from app.services.auth import CODE_TTL

router = APIRouter(
    prefix="/api/v1/auth", dependencies=[Depends(verify_csrf)], responses={"default": {"model": ErrorEnvelope}},
)


@router.get("/csrf")
def csrf_token(request: Request, response: Response) -> CsrfToken:
    return CsrfToken(csrf_token=csrf_for(request, response))


@router.post("/register", status_code=202)
def register(payload: Register, request: Request, response: Response) -> Accepted:
    token = auth_service(request).register(payload, credentials(request), client_ip(request))
    set_cookie(request, response, ENROLLMENT_COOKIE, token, max_age=CODE_TTL)
    return Accepted()


@router.post("/verify-email")
def verify_email(payload: VerifyCode, request: Request, response: Response) -> Account:
    account, token, migrated = auth_service(request).verify_email(
        payload, credentials(request), get_cookie(request, ENROLLMENT_COOKIE), client_ip(request),
    )
    set_account_cookie(request, response, token)
    clear_cookie(request, response, ENROLLMENT_COOKIE)
    if migrated:
        clear_guest_cookie(request, response)
    return account


@router.post("/login")
def login(payload: Login, request: Request, response: Response) -> Account:
    account, token = auth_service(request).login(payload, get_cookie(request, SESSION_COOKIE), client_ip(request))
    set_account_cookie(request, response, token, payload.remember_me)
    clear_cookie(request, response, ENROLLMENT_COOKIE)
    return account


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response) -> None:
    auth_service(request).logout(get_cookie(request, SESSION_COOKIE))
    clear_cookie(request, response, SESSION_COOKIE)
    clear_cookie(request, response, CSRF_COOKIE)


@router.get("/me")
def profile(request: Request) -> Account:
    return auth_service(request).profile(get_cookie(request, SESSION_COOKIE))


@router.patch("/me")
def rename(payload: Name, request: Request) -> Account:
    return auth_service(request).rename(get_cookie(request, SESSION_COOKIE), payload.name)


@router.get("/me/learning-paths")
def account_paths(request: Request) -> AccountPaths:
    paths = request.app.state.learning_service.list_account_paths(get_cookie(request, SESSION_COOKIE))
    return AccountPaths(learning_paths=paths)


@router.post("/password/change", status_code=204)
def change_password(payload: ChangePassword, request: Request, response: Response) -> None:
    token, remember = auth_service(request).change_password(
        get_cookie(request, SESSION_COOKIE), payload, client_ip(request),
    )
    set_account_cookie(request, response, token, remember)


@router.post("/password/forgot", status_code=202)
def forgot_password(payload: EmailAddress, request: Request) -> Accepted:
    auth_service(request).forgot_password(payload.email, client_ip(request))
    return Accepted()


@router.post("/password/reset", status_code=204)
def reset_password(payload: ResetPassword, request: Request) -> None:
    auth_service(request).reset_password(payload, client_ip(request))
