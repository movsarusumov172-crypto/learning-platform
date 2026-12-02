import json
from hashlib import sha256
from pathlib import Path
from sqlite3 import Connection, Row
from uuid import uuid4

from app.database.connection import connect
from app.database.identity import Credentials, learning_owner, new_guest, require_account, require_learning_owner
from app.database.learning_store import (
    owned_lesson, owned_path, path_lessons, save_content, set_status,
)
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
from app.services.starter_courses import StarterStage, starter_program

ANSWERABLE = {"multiple_choice", "text_input", "practice"}


def save_starter_stage(
    connection: Connection, path_id: str, position: int, stage: StarterStage
) -> None:
    stage_id = uuid4().hex
    connection.execute(
        "INSERT INTO stages (id, path_id, position, title) VALUES (?, ?, ?, ?)",
        (stage_id, path_id, position, stage.title),
    )
    for lesson_position, lesson in enumerate(stage.lessons):
        lesson_id = uuid4().hex
        connection.execute(
            "INSERT INTO lessons (id, stage_id, position, title, objective) VALUES (?, ?, ?, ?, ?)",
            (lesson_id, stage_id, lesson_position, lesson.title, lesson.objective),
        )
        first = position == 0 and lesson_position == 0
        connection.execute(
            "INSERT INTO lesson_progress (lesson_id, status) VALUES (?, ?)",
            (lesson_id, "available" if first else "locked"),
        )
        save_content(connection, lesson_id, lesson.blocks, lesson.assessments)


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
    stages: dict[str, MapStage] = {}
    for lesson in lessons[:shown]:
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

        program = starter_program(direction_id, request.current_level)
        path_id = uuid4().hex
        new_token = None
        with connect(self.database_path, write=True) as connection:
            owner = learning_owner(connection, credentials)
            if owner is None:
                owner, new_token = new_guest(connection)

            connection.execute(
                "INSERT INTO learning_paths "
                "(id, guest_id, title, topic, current_level, learning_goal, diagnostic_level) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (path_id, owner, program.title, topic, request.current_level, request.learning_goal,
                 request.diagnostic_level),
            )
            for position, stage in enumerate(program.stages):
                save_starter_stage(connection, path_id, position, stage)
            response = map_path(require_path(connection, owner, path_id), path_lessons(connection, path_id))
        return response, new_token

    def create_generated_path(
        self, credentials: Credentials, request: CreatePath, topic: str,
    ) -> tuple[LearningPath, str | None]:
        """Save the path at once and let the builder generate the course in the background.

        The outline and the first lesson take 20-40 s, longer than the web proxy waits.
        """
        path_id = uuid4().hex
        new_token = None
        with connect(self.database_path, write=True) as connection:
            owner = learning_owner(connection, credentials)
            if owner is None:
                owner, new_token = new_guest(connection)
            connection.execute(
                "INSERT INTO learning_paths "
                "(id, guest_id, title, topic, current_level, learning_goal, diagnostic_level, "
                "generation_status, lesson_window) VALUES (?, ?, ?, ?, ?, ?, ?, 'generating', ?)",
                (path_id, owner, topic, topic, request.current_level, request.learning_goal,
                 request.diagnostic_level, LESSONS_PER_STEP),
            )
            response = map_path(require_path(connection, owner, path_id), [])
        self.builder.start_course(path_id)
        return response, new_token

    def list_account_paths(self, token: str | None) -> list[LearningPath]:
        with connect(self.database_path) as connection:
            owner = require_account(connection, token)["owner_id"]
            paths = connection.execute("SELECT * FROM learning_paths WHERE guest_id = ? AND lifecycle = 'active' ORDER BY rowid", (owner,))
            return [map_path(path, path_lessons(connection, path["id"])) for path in paths]

    def list_paths(self, credentials: Credentials, lifecycle: str) -> list[LearningPath]:
        with connect(self.database_path) as connection:
            owner = require_learning_owner(connection, credentials)
            paths = connection.execute(
                "SELECT * FROM learning_paths WHERE guest_id = ? AND lifecycle = ? ORDER BY rowid",
                (owner, lifecycle),
            ).fetchall()
            return [map_path(path, path_lessons(connection, path["id"])) for path in paths]

    def set_path_lifecycle(self, credentials: Credentials, path_id: str, lifecycle: str) -> None:
        with connect(self.database_path, write=True) as connection:
            owner = require_learning_owner(connection, credentials)
            path = connection.execute(
                "SELECT lifecycle FROM learning_paths WHERE id = ? AND guest_id = ?", (path_id, owner),
            ).fetchone()
            if path is None or (path["lifecycle"] == "deleted" and lifecycle != "deleted"):
                raise ApiError(404, "path_not_found", "Learning path not found.")
            connection.execute("UPDATE learning_paths SET lifecycle = ? WHERE id = ? AND guest_id = ?",
                               (lifecycle, path_id, owner))

    def get_path(self, credentials: Credentials, path_id: str) -> LearningPath:
        with connect(self.database_path) as connection:
            path = require_path(connection, require_learning_owner(connection, credentials), path_id)
            return map_path(path, path_lessons(connection, path_id))

    def get_progress(self, credentials: Credentials, path_id: str) -> Progress:
        with connect(self.database_path) as connection:
            require_path(connection, require_learning_owner(connection, credentials), path_id)
            return progress_for(path_lessons(connection, path_id))

    def start_lesson(self, credentials: Credentials, path_id: str, lesson_id: str) -> PublicLesson:
        from app.services.diagnostic_state import require_lesson_access

        with connect(self.database_path) as connection:
            lesson = owned_lesson(connection, require_learning_owner(connection, credentials), lesson_id)
            if lesson is None or lesson["path_id"] != path_id:
                raise ApiError(404, "lesson_not_found", "Lesson not found.")
            require_lesson_access(connection, credentials, path_id)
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
        from app.models.workspace import ExerciseAddress
        from app.services.exercise_workspace import cached_evaluation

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
            answer_hash = sha256(canonical.encode()).hexdigest()
            if submission.request_id is not None:
                request_key = connection.execute(
                    "SELECT answer_hash, request_hash FROM submission_request_keys WHERE lesson_id=? AND request_id=?",
                    (lesson_id, submission.request_id),
                ).fetchone()
                if request_key is not None and request_key["answer_hash"] != answer_hash:
                    raise ApiError(409, "request_conflict", "Request ID was already used with different answers.")
                fingerprint = sha256(json.dumps([submission.request_id, answer_hash]).encode()).hexdigest()
            else:
                fingerprint = answer_hash
            previous = replay_or_check_open(connection, lesson, fingerprint)
            if previous is not None:
                return previous

            criteria = {
                row["block_id"]: PrivateAssessment.model_validate_json(row["private_json"])
                for row in connection.execute(
                    "SELECT block_id, private_json FROM assessment_records WHERE lesson_id = ?", (lesson_id,)
                )
            }
            checked_blocks = {
                block.id: cached_evaluation(
                    connection, ExerciseAddress(lesson["path_id"], lesson_id, block.id),
                    answers[block.id],
                )
                for block in blocks if block.type == "practice"
            }
        # Published grading can make network calls. Close the read transaction before grading.
        results = []
        for block in blocks:
            checked = checked_blocks.get(block.id)
            if checked is not None:
                results.append(checked)
                continue
            evaluation = self.engine.evaluate_answer(block, answers[block.id], criteria[block.id])
            results.append(BlockResult(
                block_id=block.id, is_correct=evaluation.is_correct,
                feedback=evaluation.feedback, hint=evaluation.hint,
            ))

        with connect(self.database_path, write=True) as connection:
            lesson = require_submittable_lesson(connection, credentials, lesson_id)
            if submission.request_id is not None:
                request_key = connection.execute(
                    "SELECT answer_hash FROM submission_request_keys WHERE lesson_id=? AND request_id=?",
                    (lesson_id, submission.request_id),
                ).fetchone()
                if request_key is not None and request_key["answer_hash"] != answer_hash:
                    raise ApiError(409, "request_conflict", "Request ID was already used with different answers.")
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
            cursor = connection.execute(
                "INSERT INTO attempts (lesson_id, request_hash, answers_json, result_json) VALUES (?, ?, ?, ?)",
                (lesson_id, fingerprint, canonical, result.model_dump_json()),
            )
            if submission.request_id is not None:
                connection.execute("INSERT INTO submission_request_keys(lesson_id,request_id,answer_hash,request_hash) VALUES (?,?,?,?)",
                                   (lesson_id, submission.request_id, answer_hash, fingerprint))
            from app.services.answer_events import record_event
            for block_result in results:
                record_event(connection, lesson_id, block_result.block_id, "lesson", cursor.lastrowid,
                             block_result.is_correct, block_result.feedback, block_result.hint,
                             answers[block_result.block_id].model_dump_json())
            if completed:
                from app.services.xp import award, configured_int
                owner = require_learning_owner(connection, credentials)
                lineage = connection.execute("SELECT root_lesson_id FROM lesson_lineage WHERE lesson_id=?", (lesson_id,)).fetchone()
                root_lesson = lineage[0] if lineage else lesson_id
                award(connection, owner, f"lesson:{root_lesson}", "lesson_completed", configured_int("LEARNING_XP_LESSON", 50))
                from app.services.daily_goals import check_goal, current_day
                check_goal(connection, owner, current_day())
                if all(row["status"] == "completed" for row in lessons):
                    lineage = connection.execute("SELECT root_path_id FROM course_runs WHERE path_id=?", (lesson['path_id'],)).fetchone()
                    root_path = lineage[0] if lineage else lesson['path_id']
                    award(connection, owner, f"course:{root_path}", "course_completed", configured_int("LEARNING_XP_COURSE", 200))
            from app.services.review import initial_interval
            connection.executemany(
                "INSERT OR IGNORE INTO review_items(lesson_id,block_id,due_at) VALUES (?,?,unixepoch()+?)",
                [(lesson_id, block.id, initial_interval() * 86400) for block in blocks],
            )
        if completed:
            # Passing a step's exam reveals the next lessons; generate them before they are opened.
            self.builder.prefetch_revealed_lessons(lesson["path_id"])
        return result
