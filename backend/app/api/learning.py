from fastapi import APIRouter, Depends, Request, Response

from app.api.security import credentials, protect_learning, set_guest_cookie
from app.models.learning import CreatePath, Direction, Directions, ErrorEnvelope, LearningPath, Progress, Specialization
from app.models.lesson import PublicLesson
from app.models.submission import Submission, SubmissionResult
from app.services.learning import LearningService
from app.services.reference_course import COURSE_TOPIC, DIRECTION_ID, SPECIALIZATION_ID

router = APIRouter(
    prefix="/api/v1", dependencies=[Depends(protect_learning)],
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
    path, token = service(request).create_path(credentials(request), payload)
    if token is not None:
        set_guest_cookie(request, response, token)
    return path


@router.get("/learning-paths/{path_id}")
def get_path(path_id: str, request: Request) -> LearningPath:
    return service(request).get_path(credentials(request), path_id)


@router.get("/learning-paths/{path_id}/progress")
def get_progress(path_id: str, request: Request) -> Progress:
    return service(request).get_progress(credentials(request), path_id)


@router.post("/learning-paths/{path_id}/lessons/{lesson_id}/start", response_model_exclude_none=True)
def start_lesson(path_id: str, lesson_id: str, request: Request) -> PublicLesson:
    return service(request).start_lesson(credentials(request), path_id, lesson_id)


@router.post("/lessons/{lesson_id}/submissions")
def submit(lesson_id: str, payload: Submission, request: Request) -> SubmissionResult:
    return service(request).submit(credentials(request), lesson_id, payload)
