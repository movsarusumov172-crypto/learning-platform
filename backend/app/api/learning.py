from fastapi import APIRouter, Depends, Request, Response
from typing import Literal

from app.api.security import credentials, protect_learning, set_guest_cookie
from app.database.connection import connect
from app.database.identity import learning_owner, new_guest
from app.models.learning import CreatePath, Direction, Directions, ErrorEnvelope, LearningPath, Progress, Specialization
from app.models.lesson import PublicLesson
from app.models.mentor import DiagnosticStart, MentorRequest
from app.models.submission import Submission, SubmissionResult
from app.services.learning import LearningService
from app.services.reference_course import COURSE_TOPIC, DIRECTION_ID, SPECIALIZATION_ID
from app.services.statistics import statistics
from app.services.diagnostic_flow import start_diagnostic, submit_diagnostic
from app.services.mentor import mentor_message

router = APIRouter(
    prefix="/api/v1", dependencies=[Depends(protect_learning)],
    responses={"default": {"model": ErrorEnvelope}},
)


def service(request: Request) -> LearningService:
    return request.app.state.learning_service


@router.post("/guest-session")
def establish_guest_session(request: Request, response: Response) -> dict[str, str]:
    with connect(request.app.state.settings.database_path, write=True) as connection:
        owner = learning_owner(connection, credentials(request))
        if owner is None:
            _, token = new_guest(connection)
            set_guest_cookie(request, response, token)
    return {"status": "ready"}


@router.post("/mentor/messages")
def mentor(payload: MentorRequest, request: Request) -> dict:
    return mentor_message(service(request), credentials(request), payload)


@router.post("/learning-paths/{path_id}/diagnostics")
def diagnostic(path_id: str, payload: DiagnosticStart, request: Request) -> dict:
    return start_diagnostic(service(request), credentials(request), path_id, payload.level)


@router.post("/learning-paths/{path_id}/diagnostics/{lesson_id}/submissions")
def diagnostic_submission(path_id: str, lesson_id: str, payload: Submission, request: Request) -> dict:
    return submit_diagnostic(service(request), credentials(request), path_id, lesson_id, payload)


@router.get("/statistics")
def overall_statistics(request: Request) -> dict:
    return statistics(request.app.state.settings.database_path, credentials(request))


@router.get("/learning-paths/{path_id}/statistics")
def course_statistics(path_id: str, request: Request) -> dict:
    return statistics(request.app.state.settings.database_path, credentials(request), path_id)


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


@router.get("/learning-paths")
def list_paths(request: Request, lifecycle: Literal["active", "archived"] = "active") -> list[LearningPath]:
    return service(request).list_paths(credentials(request), lifecycle)


@router.post("/learning-paths/{path_id}/archive", status_code=204)
def archive_path(path_id: str, request: Request) -> None:
    service(request).set_path_lifecycle(credentials(request), path_id, "archived")


@router.post("/learning-paths/{path_id}/restore", status_code=204)
def restore_path(path_id: str, request: Request) -> None:
    service(request).set_path_lifecycle(credentials(request), path_id, "active")


@router.delete("/learning-paths/{path_id}", status_code=204)
def delete_path(path_id: str, request: Request) -> None:
    service(request).set_path_lifecycle(credentials(request), path_id, "deleted")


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
