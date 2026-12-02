import json
from hashlib import sha256
from pathlib import Path
from sqlite3 import Connection, Row
from uuid import uuid4

from app.database.connection import connect
from app.database.identity import Credentials, learning_owner, new_guest, require_account, require_learning_owner
from app.database.learning_store import owned_lesson, owned_path, path_lessons, set_status

from app.models.learning import CreatePath, LearningPath, MapLesson, MapStage, Progress
from app.models.lesson import PublicLesson
from app.models.submission import BlockResult, Score, SubmissionResult, validate_submission
from app.services.course_builder import (
    LESSONS_PER_STEP, BackgroundRunner, CourseBuilder, revealed_count,
)
from app.services.directions import catalog_topic, starter_direction_for_topic
from app.services.errors import ApiError
from app.services.lesson_engine import LessonEngine, PrivateAssessment
from app.services.published_engine import PublishedEngineCourse
from app.services.starter_courses import starter_lessons
from app.services.reference_course import (
    COURSE_TITLE, DIRECTION_ID, STAGE_TITLE,
)

ANSWERABLE = {"multiple_choice", "text_input", "practice"}


def require_path(connection: Connection, owner: int, path_id: str) -> Row:
    path = owned_path(connection, owner, path_id)
    if path is None:
        raise ApiError(404, "path_not_found", "Learning path not found.")
    return path


def progress_for(lessons: list[Row]) -> Progress:
    return Progress(
        completed_lessons=sum(lesson["status"] == "completed" for lesson in lessons),
        total_lessons=len(lessons),
    )


def path_status(path: Row, progress: Progress) -> str:
    if path["generation_status"] == "generating":
        return "generating"
    if path["generation_status"] == "failed":
        return "failed"
    return "completed" if progress.completed_lessons == progress.total_lessons else "active"


def map_path(path: Row, lessons: list[Row]) -> LearningPath:
    progress = progress_for(lessons)
    shown = revealed_count(progress.completed_lessons, path["lesson_window"], len(lessons))
    revealed = lessons[:shown]
    stages: dict[str, MapStage] = {}
    for lesson in revealed:
        stage_id = lesson["stage_id"]
        if stage_id not in stages:
            stages[stage_id] = MapStage(id=stage_id, title=lesson["stage_title"], lessons=[])
        status = "in_progress" if lesson["status"] == "submitted" else lesson["status"]
        stages[stage_id].lessons.append(MapLesson(id=lesson["id"], title=lesson["title"], status=status))

    return LearningPath(
        id=path["id"], title=path["title"], topic=path["topic"],
        current_level=path["current_level"], learning_goal=path["learning_goal"],
        status=path_status(path, progress), stages=list(stages.values()),
    )


def public_lesson(connection: Connection, lesson: Row, status: str) -> PublicLesson:
    blocks = connection.execute(
        "SELECT public_json FROM lesson_blocks WHERE lesson_id = ? ORDER BY position", (lesson["id"],)
    )
    return PublicLesson.model_validate({
        "contract_version": "1.0", "id": lesson["id"], "path_id": lesson["path_id"],
        "title": lesson["title"], "status": status,
        "blocks": [json.loads(row["public_json"]) for row in blocks],
    })


def require_submittable_lesson(connection: Connection, credentials: Credentials, lesson_id: str) -> Row:
    lesson = owned_lesson(connection, require_learning_owner(connection, credentials), lesson_id)
    if lesson is None:
        raise ApiError(404, "lesson_not_found", "Lesson not found.")
    if lesson["status"] not in {"in_progress", "submitted", "completed"}:
        raise ApiError(409, "lesson_not_started", "Open the available lesson before submitting.")
    return lesson


def replay_or_check_open(connection: Connection, lesson: Row, fingerprint: str) -> SubmissionResult | None:
    previous = connection.execute(
        "SELECT result_json FROM attempts WHERE lesson_id = ? AND request_hash = ?",
        (lesson["id"], fingerprint),
    ).fetchone()
    if previous is not None:
        return SubmissionResult.model_validate_json(previous["result_json"])
    if lesson["status"] == "completed":
        raise ApiError(409, "lesson_completed", "This lesson is already completed.")
    return None


class LearningService:
    def __init__(
        self,
        database_path: Path,
        engine: LessonEngine,
        run_in_background: BackgroundRunner | None = None,
    ) -> None:
        self.database_path = database_path
        self.engine = engine
        self.builder = CourseBuilder(database_path, engine, run_in_background)

    def create_path(self, credentials: Credentials, request: CreatePath) -> tuple[LearningPath, str | None]:
        if request.custom_topic is not None:
            direction_id = starter_direction_for_topic(request.custom_topic)
            if direction_id is None:
                if isinstance(self.engine, PublishedEngineCourse):
                    return self.create_generated_path(credentials, request, request.custom_topic.strip())
                raise ApiError(503, "generation_unavailable", "Course generation is temporarily unavailable.")
            topic = catalog_topic(direction_id, None)
        else:
            direction_id = request.direction_id
            topic = catalog_topic(direction_id, request.specialization_id)
        if direction_id is None or topic is None:
            raise ApiError(404, "direction_not_found", "Direction or specialization not found.")

        path_id, stage_id = uuid4().hex, uuid4().hex
        snapshots = []
        for starter in starter_lessons(direction_id):
            lesson = PublicLesson.model_validate({
                "contract_version": "1.0", "id": uuid4().hex, "path_id": path_id,
                "title": starter.title, "status": "not_started",
                "blocks": [block.model_dump(exclude_none=True) for block in starter.blocks],
            })
            answerable_ids = {block.id for block in lesson.blocks if block.type in ANSWERABLE}
            if (
                not answerable_ids
                or {record.block_id for record in starter.assessments} != answerable_ids
                or len(starter.assessments) != len(answerable_ids)
            ):
                raise RuntimeError("Private criteria must match every answerable block exactly once")
            snapshots.append((lesson, starter.assessments))

        new_token = None
        with connect(self.database_path, write=True) as connection:
            owner = learning_owner(connection, credentials)
            if owner is None:
                owner, new_token = new_guest(connection)

            connection.execute(
                """INSERT INTO learning_paths (id, guest_id, title, topic, current_level, learning_goal)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (path_id, owner, COURSE_TITLE if direction_id == DIRECTION_ID else topic, topic,
                 request.current_level, request.learning_goal),
            )
            connection.execute(
                "INSERT INTO stages (id, path_id, position, title) VALUES (?, ?, 0, ?)",
                (stage_id, path_id, STAGE_TITLE if direction_id == DIRECTION_ID else "Основы"),
            )
            for position, (lesson, assessments) in enumerate(snapshots):
                connection.execute(
                    "INSERT INTO lessons (id, stage_id, position, title) VALUES (?, ?, ?, ?)",
                    (lesson.id, stage_id, position, lesson.title),
                )
                connection.execute(
                    "INSERT INTO lesson_progress (lesson_id, status) VALUES (?, ?)",
                    (lesson.id, "available" if position == 0 else "locked"),
                )
                connection.executemany(
                    "INSERT INTO lesson_blocks (lesson_id, block_id, position, public_json) VALUES (?, ?, ?, ?)",
                    [(lesson.id, block.id, index, block.model_dump_json(exclude_none=True))
                     for index, block in enumerate(lesson.blocks)],
                )
                connection.executemany(
                    "INSERT INTO assessment_records (lesson_id, block_id, private_json) VALUES (?, ?, ?)",
                    [(lesson.id, record.block_id, record.model_dump_json()) for record in assessments],
                )
            response = map_path(require_path(connection, owner, path_id), path_lessons(connection, path_id))
        return response, new_token

    def create_generated_path(
        self, credentials: Credentials, request: CreatePath, topic: str,
    ) -> tuple[LearningPath, str | None]:
        """Save the path at once and let the builder generate the course in the background."""
        path_id = uuid4().hex
        new_token = None
        with connect(self.database_path, write=True) as connection:
            owner = learning_owner(connection, credentials)
            if owner is None:
                owner, new_token = new_guest(connection)
            connection.execute(
                "INSERT INTO learning_paths "
                "(id, guest_id, title, topic, current_level, learning_goal, "
                "generation_status, lesson_window) VALUES (?, ?, ?, ?, ?, ?, 'generating', ?)",
                (path_id, owner, topic, topic, request.current_level, request.learning_goal,
                 LESSONS_PER_STEP),
            )
            response = map_path(require_path(connection, owner, path_id), [])
        self.builder.start_course(path_id)
        return response, new_token

    def list_account_paths(self, token: str | None) -> list[LearningPath]:
        with connect(self.database_path) as connection:
            owner = require_account(connection, token)["owner_id"]
            paths = connection.execute("SELECT * FROM learning_paths WHERE guest_id = ? ORDER BY rowid", (owner,))
            return [map_path(path, path_lessons(connection, path["id"])) for path in paths]

    def get_path(self, credentials: Credentials, path_id: str) -> LearningPath:
        with connect(self.database_path) as connection:
            path = require_path(connection, require_learning_owner(connection, credentials), path_id)
            return map_path(path, path_lessons(connection, path_id))

    def get_progress(self, credentials: Credentials, path_id: str) -> Progress:
        with connect(self.database_path) as connection:
            require_path(connection, require_learning_owner(connection, credentials), path_id)
            return progress_for(path_lessons(connection, path_id))

    def start_lesson(self, credentials: Credentials, path_id: str, lesson_id: str) -> PublicLesson:
        with connect(self.database_path) as connection:
            lesson = owned_lesson(connection, require_learning_owner(connection, credentials), lesson_id)
            if lesson is None or lesson["path_id"] != path_id:
                raise ApiError(404, "lesson_not_found", "Lesson not found.")
            if lesson["status"] == "locked":
                raise ApiError(409, "lesson_locked", "Complete the previous lesson first.")
            if lesson["status"] == "completed":
                raise ApiError(409, "lesson_completed", "This lesson is already completed.")
            objective = connection.execute(
                "SELECT objective FROM lessons WHERE id = ?", (lesson_id,),
            ).fetchone()["objective"]
            has_blocks = connection.execute(
                "SELECT 1 FROM lesson_blocks WHERE lesson_id = ? LIMIT 1", (lesson_id,),
            ).fetchone() is not None
        if not has_blocks:
            if objective is None or not isinstance(self.engine, PublishedEngineCourse):
                raise ApiError(503, "generation_unavailable", "Course generation is temporarily unavailable.")
            # Usually the builder has written the lesson ahead; otherwise it is queued now.
            if not self.builder.wait_for_lesson(lesson_id):
                raise ApiError(503, "lesson_generating", "The lesson is still being generated.")
        with connect(self.database_path, write=True) as connection:
            lesson = owned_lesson(connection, require_learning_owner(connection, credentials), lesson_id)
            if lesson is None or lesson["path_id"] != path_id:
                raise ApiError(404, "lesson_not_found", "Lesson not found.")
            if lesson["status"] == "locked":
                raise ApiError(409, "lesson_locked", "Complete the previous lesson first.")
            if lesson["status"] == "completed":
                raise ApiError(409, "lesson_completed", "This lesson is already completed.")
            set_status(connection, lesson_id, "in_progress")
            return public_lesson(connection, lesson, "in_progress")

    def submit(self, credentials: Credentials, lesson_id: str, payload: object) -> SubmissionResult:
        with connect(self.database_path) as connection:
            lesson = require_submittable_lesson(connection, credentials, lesson_id)
            public = public_lesson(connection, lesson, lesson["status"])
            try:
                submission = validate_submission(public, payload)
            except ValueError:
                raise ApiError(422, "invalid_answers", "Answers do not match the lesson blocks.") from None

            blocks = [block for block in public.blocks if block.type in ANSWERABLE]
            if len(submission.answers) != len(blocks):
                raise ApiError(422, "incomplete_submission", "Submit an answer for every interactive block.")
            answers = {answer.block_id: answer.value for answer in submission.answers}
            canonical = json.dumps(
                {block_id: value.model_dump() for block_id, value in answers.items()},
                sort_keys=True, ensure_ascii=True, separators=(",", ":"),
            )
            fingerprint = sha256(canonical.encode()).hexdigest()
            previous = replay_or_check_open(connection, lesson, fingerprint)
            if previous is not None:
                return previous

            criteria = {
                row["block_id"]: PrivateAssessment.model_validate_json(row["private_json"])
                for row in connection.execute(
                    "SELECT block_id, private_json FROM assessment_records WHERE lesson_id = ?", (lesson_id,)
                )
            }
        # Published grading can make network calls. Close the read transaction before grading.
        results = []
        for block in blocks:
            evaluation = self.engine.evaluate_answer(block, answers[block.id], criteria[block.id])
            results.append(BlockResult(
                block_id=block.id, is_correct=evaluation.is_correct,
                feedback=evaluation.feedback, hint=evaluation.hint,
            ))

        with connect(self.database_path, write=True) as connection:
            lesson = require_submittable_lesson(connection, credentials, lesson_id)
            previous = replay_or_check_open(connection, lesson, fingerprint)
            if previous is not None:
                return previous
            correct = sum(result.is_correct for result in results)
            completed = correct == len(blocks)
            state = "completed" if completed else "submitted"
            set_status(connection, lesson_id, state)
            lessons = path_lessons(connection, lesson["path_id"])
            if completed:
                following = next((row for row in lessons if row["status"] == "locked"), None)
                if following is not None:
                    set_status(connection, following["id"], "available")

            result = SubmissionResult(
                lesson_id=lesson_id, status=state, score=Score(value=correct, maximum=len(blocks)),
                feedback="Урок пройден." if completed else "Изучите подсказки и попробуйте ещё раз.",
                results=results, progress=progress_for(lessons),
            )
            connection.execute(
                "INSERT INTO attempts (lesson_id, request_hash, answers_json, result_json) VALUES (?, ?, ?, ?)",
                (lesson_id, fingerprint, canonical, result.model_dump_json()),
            )
        if completed:
            # Passing a step's exam reveals the next lessons; generate them before they are opened.
            self.builder.prefetch_revealed_lessons(lesson["path_id"])
        return result
