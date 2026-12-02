from fastapi import APIRouter, Depends, Query, Request, Response
from typing import Literal

from app.api.security import credentials, protect_learning, set_guest_cookie
from app.database.connection import connect
from app.database.identity import learning_owner, new_guest
from app.models.learning import CreatePath, Directions, ErrorEnvelope, LearningPath, MapLesson, Progress
from app.services.course_runs import RestartRequest, restart, runs
from app.services.learning_time import TimeEvent, TimeSummary, get_time
from app.services.study_sessions import SessionStart, SessionView, TimeStatistics, start as start_study, update as update_study, stats as study_stats
from app.services.errors import ApiError
from app.services.gamification import GoalUpdate, Gamification, gamification, set_goal
from app.services.favorites import Favorite, FavoriteItem, favorites, change_favorite, favorite_items, change_favorite_block
from app.services.review import ReviewItem, ReviewResult, due_reviews, submit_review, review_history
from app.services.dashboard import Dashboard, dashboard
from app.services.daily_goals import GoalInput, GoalView, put_goal, get_goal, history as goal_history, calendar as goal_calendar
from app.services.xp import history as xp_history, levels as level_history
from app.models.lesson import PublicLesson
from app.models.mentor import DiagnosticStart, MentorRequest
from app.models.submission import Submission, SubmissionResult
from app.services.learning import LearningService
from app.services.directions import learning_directions
from app.services.statistics import statistics
from app.services.mistakes import Mistake, MistakeSummary, MistakeHistoryItem, RetryRequest, RetryResult, mistakes, retry_mistake, mistake_summary, mistake_history
from app.services.diagnostic_flow import start_diagnostic, submit_diagnostic
from app.services.mentor import mentor_message
from app.services.knowledge_map import knowledge_map
from app.services.adaptive_preferences import Preferences, get_preferences, put_preferences

router = APIRouter(
    prefix="/api/v1", dependencies=[Depends(protect_learning)],
    responses={"default": {"model": ErrorEnvelope}},
)


def service(request: Request) -> LearningService:
    return request.app.state.learning_service


@router.get("/learning-paths/{path_id}/knowledge-map")
def get_knowledge_map(path_id: str, request: Request) -> dict:
    return knowledge_map(service(request), credentials(request), path_id)


@router.get("/learning-paths/{path_id}/knowledge-map/topics/{topic_id}")
def get_knowledge_topic(path_id: str, topic_id: str, request: Request) -> dict:
    result = knowledge_map(service(request), credentials(request), path_id)
    topic = next((node for node in result['nodes'] if node['id'] == topic_id), None)
    if topic is None:
        raise ApiError(404, 'topic_not_found', 'Knowledge topic not found.')
    return topic


@router.get("/learning-paths/{path_id}/knowledge-map/topics")
def list_knowledge_topics(path_id: str, request: Request, status: Literal['not_started', 'learning', 'weak', 'understood', 'mastered', 'needs_review'] | None = None) -> list[dict]:
    nodes = knowledge_map(service(request), credentials(request), path_id)['nodes']
    return [node for node in nodes if status is None or node['status'] == status]


@router.get("/learning-paths/{path_id}/adaptive-preferences")
def get_adaptive_preferences(path_id: str, request: Request) -> dict:
    return get_preferences(service(request), credentials(request), path_id)


@router.put("/learning-paths/{path_id}/adaptive-preferences")
def update_adaptive_preferences(path_id: str, payload: Preferences, request: Request) -> dict:
    return put_preferences(service(request), credentials(request), path_id, payload)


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
    get_time(service(request), credentials(request), path_id)
    raise ApiError(409, "client_time_disabled", "Client-reported time is disabled; use a server learning session.")


@router.get("/learning-paths/{path_id}/time", response_model=TimeSummary)
def learning_time(path_id: str, request: Request) -> TimeSummary:
    return get_time(service(request), credentials(request), path_id)


@router.post("/learning-paths/{path_id}/study-sessions", response_model=SessionView)
def start_study_session(path_id: str, payload: SessionStart, request: Request) -> SessionView:
    return start_study(service(request), credentials(request), path_id, payload)


@router.post("/study-sessions/{session_id}/{action}", response_model=SessionView)
def update_study_session(session_id: str, action: Literal["heartbeat", "pause", "resume", "finish"], request: Request) -> SessionView:
    return update_study(service(request), credentials(request), session_id, action)


@router.get("/learning-time/statistics", response_model=TimeStatistics)
def learning_time_stats(request: Request, path_id: str | None = None) -> TimeStatistics:
    return study_stats(service(request), credentials(request), path_id)


@router.get("/xp/history")
def list_xp_history(request: Request) -> list[dict]:
    return xp_history(service(request), credentials(request))


@router.get("/levels/history")
def list_level_history(request: Request) -> list[dict]:
    return level_history(service(request), credentials(request))


@router.get("/gamification", response_model=Gamification)
def get_gamification(request: Request) -> Gamification:
    return gamification(service(request), credentials(request))


@router.put("/daily-goal", response_model=Gamification)
def update_goal(payload: GoalUpdate, request: Request) -> Gamification:
    return set_goal(service(request), credentials(request), payload)


@router.get("/daily-goals", response_model=GoalView | None)
def get_daily_goal(request: Request) -> GoalView | None:
    return get_goal(service(request), credentials(request))


@router.put("/daily-goals", response_model=GoalView)
def put_daily_goal(payload: GoalInput, request: Request) -> GoalView:
    return put_goal(service(request), credentials(request), payload)


@router.get("/daily-goals/history")
def list_daily_goal_history(request: Request) -> list[dict]:
    return goal_history(service(request), credentials(request))


@router.get("/daily-goals/calendar")
def list_daily_goal_calendar(request: Request) -> list[dict]:
    return goal_calendar(service(request), credentials(request))


@router.get("/favorites", response_model=list[Favorite])
def list_favorites(request: Request) -> list[Favorite]:
    return favorites(service(request), credentials(request))


@router.put("/lessons/{lesson_id}/favorite", status_code=204)
def favorite(lesson_id: str, request: Request) -> None:
    change_favorite(service(request), credentials(request), lesson_id, True)


@router.delete("/lessons/{lesson_id}/favorite", status_code=204)
def unfavorite(lesson_id: str, request: Request) -> None:
    change_favorite(service(request), credentials(request), lesson_id, False)


@router.get("/favorites/items", response_model=list[FavoriteItem])
def list_favorite_items(request: Request, type: Literal["lesson", "exercise"] | None = None, path_id: str | None = None) -> list[FavoriteItem]:
    return favorite_items(service(request), credentials(request), type, path_id)


@router.put("/lessons/{lesson_id}/blocks/{block_id}/favorite", status_code=204)
def favorite_block(lesson_id: str, block_id: str, request: Request) -> None:
    change_favorite_block(service(request), credentials(request), lesson_id, block_id, True)


@router.delete("/lessons/{lesson_id}/blocks/{block_id}/favorite", status_code=204)
def unfavorite_block(lesson_id: str, block_id: str, request: Request) -> None:
    change_favorite_block(service(request), credentials(request), lesson_id, block_id, False)


@router.get("/reviews/due", response_model=list[ReviewItem])
def reviews_due(request: Request) -> list[ReviewItem]:
    return due_reviews(service(request), credentials(request))


@router.get("/reviews/history", response_model=list[ReviewResult])
def reviews_history(request: Request, limit: int | None = Query(default=None, ge=1, le=100), offset: int = Query(default=0, ge=0)) -> list[ReviewResult]:
    return review_history(service(request), credentials(request), limit, offset)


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
def list_paths(
    request: Request, lifecycle: Literal["active", "archived"] = "active",
    status: Literal["active", "completed"] | None = None,
    search: str | None = Query(default=None, max_length=200),
    sort: Literal["title_asc", "title_desc"] | None = None,
) -> list[LearningPath]:
    paths = service(request).list_paths(credentials(request), lifecycle)
    query = search.strip().casefold() if search else ""
    paths = [path for path in paths if (status is None or path.status == status)
             and (not query or query in path.title.casefold() or query in path.topic.casefold())]
    if sort:
        paths.sort(key=lambda path: path.title.casefold(), reverse=sort == "title_desc")
    return paths


@router.post("/learning-paths/{path_id}/archive", status_code=204)
def archive_path(path_id: str, request: Request) -> None:
    service(request).set_path_lifecycle(credentials(request), path_id, "archived")


@router.post("/learning-paths/{path_id}/restore", status_code=204)
def restore_path(path_id: str, request: Request) -> None:
    service(request).set_path_lifecycle(credentials(request), path_id, "active")


@router.delete("/learning-paths/{path_id}", status_code=204)
def delete_path(path_id: str, request: Request) -> None:
    service(request).set_path_lifecycle(credentials(request), path_id, "deleted")


@router.post("/learning-paths/{path_id}/restart", response_model=LearningPath)
def restart_course(path_id: str, payload: RestartRequest, request: Request) -> LearningPath:
    return restart(service(request), credentials(request), path_id, payload)


@router.get("/learning-paths/{path_id}/runs", response_model=list[LearningPath])
def course_runs(path_id: str, request: Request) -> list[LearningPath]:
    return runs(service(request), credentials(request), path_id)


@router.get("/learning-paths/{path_id}/next-lesson", response_model=MapLesson | None)
def next_lesson(path_id: str, request: Request) -> MapLesson | None:
    path = service(request).get_path(credentials(request), path_id)
    return next((lesson for stage in path.stages for lesson in stage.lessons if lesson.status in {"available", "in_progress"}), None)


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
