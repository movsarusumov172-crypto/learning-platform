from fastapi import Request, Response

from app.database.identity import GUEST_TTL, REMEMBER_TTL, Credentials
from app.services.auth import CSRF_TTL, AuthService
from app.services.errors import ApiError

GUEST_COOKIE = "learning_guest"
SESSION_COOKIE = "learning_session"
CSRF_COOKIE = "learning_csrf"
ENROLLMENT_COOKIE = "learning_enrollment"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def cookie_name(request: Request, name: str) -> str:
    return f"__Host-{name}" if request.app.state.settings.secure_cookie else name


def get_cookie(request: Request, name: str) -> str | None:
    return request.cookies.get(cookie_name(request, name))


def set_cookie(request: Request, response: Response, name: str, token: str, max_age: int | None = None) -> None:
    response.set_cookie(
        cookie_name(request, name), token, max_age=max_age, path="/", httponly=True,
        secure=request.app.state.settings.secure_cookie, samesite="lax",
    )


def clear_cookie(request: Request, response: Response, name: str) -> None:
    response.delete_cookie(
        cookie_name(request, name), path="/", httponly=True,
        secure=request.app.state.settings.secure_cookie, samesite="lax",
    )


def set_guest_cookie(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        GUEST_COOKIE, token, max_age=GUEST_TTL, path="/api/v1", httponly=True,
        secure=request.app.state.settings.secure_cookie, samesite="lax",
    )


def clear_guest_cookie(request: Request, response: Response) -> None:
    response.delete_cookie(
        GUEST_COOKIE, path="/api/v1", httponly=True, secure=request.app.state.settings.secure_cookie, samesite="lax",
    )


def credentials(request: Request) -> Credentials:
    return Credentials(guest=request.cookies.get(GUEST_COOKIE), account=get_cookie(request, SESSION_COOKIE))


def auth_service(request: Request) -> AuthService:
    service = request.app.state.auth_service
    if service is None:
        raise ApiError(503, "auth_unavailable", "Account authentication is not configured.")
    return service


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def verify_origin(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("origin")
    own_origin = f"{request.url.scheme}://{request.url.netloc}"
    trusted = origin == own_origin or origin in request.app.state.settings.frontend_origins
    if (origin is not None and not trusted) or (origin is None and request.headers.get("sec-fetch-site") == "cross-site"):
        raise ApiError(403, "origin_not_allowed", "Request origin is not allowed.")


def verify_csrf(request: Request) -> None:
    verify_origin(request)
    if request.method in SAFE_METHODS:
        return
    token = get_cookie(request, SESSION_COOKIE)
    if not auth_service(request).valid_csrf(token, get_cookie(request, CSRF_COOKIE), request.headers.get("x-csrf-token")):
        raise ApiError(403, "csrf_invalid", "A valid CSRF token is required.")


def protect_learning(request: Request) -> None:
    if get_cookie(request, SESSION_COOKIE) is None:
        verify_origin(request)
    else:
        verify_csrf(request)


def set_account_cookie(request: Request, response: Response, token: str, remember: bool = False) -> None:
    set_cookie(request, response, SESSION_COOKIE, token, max_age=REMEMBER_TTL if remember else None)
    clear_cookie(request, response, CSRF_COOKIE)


def csrf_for(request: Request, response: Response) -> str:
    token = auth_service(request).make_csrf(get_cookie(request, SESSION_COOKIE), get_cookie(request, CSRF_COOKIE))
    set_cookie(request, response, CSRF_COOKIE, token, max_age=CSRF_TTL)
    return token
