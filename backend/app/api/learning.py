from fastapi import APIRouter, Depends, Request, Response
from typing import Literal

from app.api.security import credentials, protect_learning, set_guest_cookie
from app.database.connection import connect
from app.database.identity import learning_owner, new_guest
from app.models.learning import CreatePath, Directions, ErrorEnvelope, LearningPath, Progress
from app.services.learning_time import TimeEvent, TimeSummary, add_time, get_time
from app.services.gamification import GoalUpdate, Gamification, gamification, set_goal
from app.services.favorites import Favorite, favorites, change_favorite
from app.services.review import ReviewItem, ReviewResult, due_reviews, submit_review, review_history
from app.services.dashboard import Dashboard, dashboard
from app.models.lesson import PublicLesson
from app.models.diagnostic import DiagnosticChoice, DiagnosticLevelChange, DiagnosticSubmission
from app.models.mentor import DiagnosticStart, MentorRequest
from app.models.submission import Submission, SubmissionResult
from app.models.submission import BlockResult
from app.models.workspace import ExerciseAddress, ExerciseSubmission, WorkspaceState
from app.services.exercise_workspace import check_exercise, get_workspace
from app.services.learning import LearningService
from app.services.directions import learning_directions
from app.services.statistics import statistics
from app.services.mistakes import Mistake, MistakeSummary, MistakeHistoryItem, RetryRequest, RetryResult, mistakes, retry_mistake, mistake_summary, mistake_history
from app.services.diagnostic_flow import start_diagnostic, submit_diagnostic
from app.services.diagnostic_state import (
    choose_diagnostic_level,
    complete_diagnostic,
    get_diagnostic_state,
)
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
def diagnostic_submission(
    path_id: str, lesson_id: str, payload: DiagnosticSubmission, request: Request
) -> dict:
    return submit_diagnostic(service(request), credentials(request), path_id, lesson_id, payload)


@router.get("/learning-paths/{path_id}/diagnostics/state")
def diagnostic_state(path_id: str, request: Request) -> dict:
    return get_diagnostic_state(service(request), credentials(request), path_id)


@router.post("/learning-paths/{path_id}/diagnostics/{lesson_id}/complete")
def diagnostic_completion(path_id: str, lesson_id: str, request: Request) -> dict:
    return complete_diagnostic(service(request), credentials(request), path_id, lesson_id)


@router.post("/learning-paths/{path_id}/diagnostics/{lesson_id}/level-choice")
def diagnostic_level_choice(
    path_id: str, lesson_id: str, payload: DiagnosticChoice, request: Request
) -> dict:
    return choose_diagnostic_level(
        service(request), credentials(request),
        DiagnosticLevelChange(path_id=path_id, lesson_id=lesson_id, level=payload.level),
    )
@router.get("/mistakes", response_model=list[Mistake])
def list_mistakes(request: Request, path_id: str | None = None, topic: str | None = None,
                  status: Literal["unresolved", "corrected", "all"] = "unresolved") -> list[Mistake]:
    return mistakes(service(request), credentials(request), path_id, topic, status)


@router.get("/mistakes/summary", response_model=MistakeSummary)
def mistakes_summary(request: Request, path_id: str | None = None, topic: str | None = None) -> MistakeSummary:
    return mistake_summary(service(request), credentials(request), path_id, topic)


@router.get("/mistakes/training", response_model=list[Mistake])
def mistakes_training(request: Request, path_id: str | None = None, topic: str | None = None) -> list[Mistake]:
    return mistakes(service(request), credentials(request), path_id, topic, "unresolved")[:50]


@router.get("/lessons/{lesson_id}/mistakes/{block_id}/history", response_model=list[MistakeHistoryItem])
def list_mistake_history(lesson_id: str, block_id: str, request: Request) -> list[MistakeHistoryItem]:
    return mistake_history(service(request), credentials(request), lesson_id, block_id)


@router.post("/lessons/{lesson_id}/mistakes/{block_id}/attempts", response_model=RetryResult)
def submit_mistake(lesson_id: str, block_id: str, payload: RetryRequest, request: Request) -> RetryResult:
    return retry_mistake(service(request), credentials(request), lesson_id, block_id, payload)


@router.post("/learning-paths/{path_id}/time", response_model=TimeSummary)
def record_learning_time(path_id: str, payload: TimeEvent, request: Request) -> TimeSummary:
    return add_time(service(request), credentials(request), path_id, payload)


@router.get("/learning-paths/{path_id}/time", response_model=TimeSummary)
def learning_time(path_id: str, request: Request) -> TimeSummary:
    return get_time(service(request), credentials(request), path_id)


@router.get("/gamification", response_model=Gamification)
def get_gamification(request: Request) -> Gamification:
    return gamification(service(request), credentials(request))


@router.put("/daily-goal", response_model=Gamification)
def update_goal(payload: GoalUpdate, request: Request) -> Gamification:
    return set_goal(service(request), credentials(request), payload)


@router.get("/favorites", response_model=list[Favorite])
def list_favorites(request: Request) -> list[Favorite]:
    return favorites(service(request), credentials(request))


@router.put("/lessons/{lesson_id}/favorite", status_code=204)
def favorite(lesson_id: str, request: Request) -> None:
    change_favorite(service(request), credentials(request), lesson_id, True)


@router.delete("/lessons/{lesson_id}/favorite", status_code=204)
def unfavorite(lesson_id: str, request: Request) -> None:
    change_favorite(service(request), credentials(request), lesson_id, False)


@router.get("/reviews/due", response_model=list[ReviewItem])
def reviews_due(request: Request) -> list[ReviewItem]:
    return due_reviews(service(request), credentials(request))


@router.get("/reviews/history", response_model=list[ReviewResult])
def reviews_history(request: Request) -> list[ReviewResult]:
    return review_history(service(request), credentials(request))


@router.post("/lessons/{lesson_id}/reviews/{block_id}/attempts", response_model=ReviewResult)
def review_attempt(lesson_id: str, block_id: str, payload: RetryRequest, request: Request) -> ReviewResult:
    return submit_review(service(request), credentials(request), lesson_id, block_id, payload)


@router.get("/dashboard", response_model=Dashboard)
def get_dashboard(request: Request) -> Dashboard:
    return dashboard(service(request), credentials(request))


@router.get("/statistics")
def overall_statistics(request: Request) -> dict:
    return statistics(request.app.state.settings.database_path, credentials(request))


@router.get("/learning-paths/{path_id}/statistics")
def course_statistics(path_id: str, request: Request) -> dict:
    return statistics(request.app.state.settings.database_path, credentials(request), path_id)


@router.get("/directions")
def directions() -> Directions:
    return Directions(directions=learning_directions())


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


@router.get("/learning-paths/{path_id}/lessons/{lesson_id}/blocks/{block_id}/workspace")
def lesson_workspace(
    path_id: str, lesson_id: str, block_id: str, request: Request
) -> WorkspaceState:
    return get_workspace(
        service(request), credentials(request), ExerciseAddress(path_id, lesson_id, block_id),
    )


@router.post("/learning-paths/{path_id}/lessons/{lesson_id}/blocks/{block_id}/submissions")
def lesson_exercise_submission(
    path_id: str, lesson_id: str, block_id: str, payload: ExerciseSubmission, request: Request
) -> BlockResult:
    return check_exercise(
        service(request), credentials(request),
        ExerciseAddress(path_id, lesson_id, block_id), payload.value,
    )


@router.get("/learning-paths/{path_id}/diagnostics/{lesson_id}/blocks/{block_id}/workspace")
def diagnostic_workspace(
    path_id: str, lesson_id: str, block_id: str, request: Request
) -> WorkspaceState:
    return get_workspace(
        service(request), credentials(request),
        ExerciseAddress(path_id, lesson_id, block_id, diagnostic=True),
    )


@router.post("/learning-paths/{path_id}/diagnostics/{lesson_id}/blocks/{block_id}/submissions")
def diagnostic_exercise_submission(
    path_id: str, lesson_id: str, block_id: str, payload: ExerciseSubmission, request: Request
) -> BlockResult:
    return check_exercise(
        service(request), credentials(request),
        ExerciseAddress(path_id, lesson_id, block_id, diagnostic=True), payload.value,
    )
