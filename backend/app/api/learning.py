from fastapi import APIRouter, Depends, Request, Response

from app.models.learning import CreatePath, Direction, Directions, ErrorEnvelope, LearningPath, Progress, Specialization
from app.models.lesson import PublicLesson
from app.models.submission import Submission, SubmissionResult
from app.services.learning import GUEST_TTL, LearningError, LearningService
from app.services.reference_course import COURSE_TOPIC, DIRECTION_ID, SPECIALIZATION_ID

GUEST_COOKIE = "learning_guest"


def verify_origin(request: Request) -> None:
    if request.method != "POST":
        return
    origin = request.headers.get("origin")
    if origin is None:
        return
    own_origin = f"{request.url.scheme}://{request.url.netloc}"
    if origin != own_origin and origin not in request.app.state.settings.frontend_origins:
        raise LearningError(403, "origin_not_allowed", "Request origin is not allowed.")


router = APIRouter(
    prefix="/api/v1", dependencies=[Depends(verify_origin)],
    responses={"default": {"model": ErrorEnvelope}},
)


def service(request: Request) -> LearningService:
    return request.app.state.learning_service


@router.get("/directions")
def directions() -> Directions:
    python = Specialization(id=SPECIALIZATION_ID, title=COURSE_TOPIC)
    programming = Direction(id=DIRECTION_ID, title="Программирование", specializations=[python])
    return Directions(directions=[programming])


@router.post("/learning-paths", status_code=201)
def create_path(payload: CreatePath, request: Request, response: Response) -> LearningPath:
    path, token = service(request).create_path(request.cookies.get(GUEST_COOKIE), payload)
    if token is not None:
        response.set_cookie(
            GUEST_COOKIE, token, max_age=GUEST_TTL, path="/api/v1", httponly=True,
            secure=request.app.state.settings.secure_cookie, samesite="lax",
        )
    return path


@router.get("/learning-paths/{path_id}")
def get_path(path_id: str, request: Request) -> LearningPath:
    return service(request).get_path(request.cookies.get(GUEST_COOKIE), path_id)


@router.get("/learning-paths/{path_id}/progress")
def get_progress(path_id: str, request: Request) -> Progress:
    return service(request).get_progress(request.cookies.get(GUEST_COOKIE), path_id)


@router.post("/learning-paths/{path_id}/lessons/{lesson_id}/start", response_model_exclude_none=True)
def start_lesson(path_id: str, lesson_id: str, request: Request) -> PublicLesson:
    return service(request).start_lesson(request.cookies.get(GUEST_COOKIE), path_id, lesson_id)


@router.post("/lessons/{lesson_id}/submissions")
def submit(lesson_id: str, payload: Submission, request: Request) -> SubmissionResult:
    return service(request).submit(request.cookies.get(GUEST_COOKIE), lesson_id, payload)
