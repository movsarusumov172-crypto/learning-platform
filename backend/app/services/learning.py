import json
from hashlib import sha256
from pathlib import Path
from sqlite3 import Connection, Row
from uuid import uuid4

from app.database.connection import connect
from app.database.identity import Credentials, learning_owner, new_guest, require_account, require_learning_owner
from app.database.learning_store import owned_lesson, owned_path, path_lessons, set_status
from pydantic import Field, ValidationError

from app.models import ContractModel
from app.models.learning import CreatePath, LearningPath, MapLesson, MapStage, Progress
from app.models.lesson import PublicLesson
from app.models.submission import BlockResult, Score, SubmissionResult, validate_submission
from app.services.directions import catalog_topic, starter_direction_for_topic
from app.services.errors import ApiError
from app.services.lesson_engine import LessonEngine, PrivateAssessment
from app.services.published_engine import PublishedEngineCourse
from app.services.starter_courses import starter_lessons
from app.services.reference_course import (
    COURSE_TITLE, DIRECTION_ID, STAGE_TITLE,
)

ANSWERABLE = {"multiple_choice", "text_input", "practice"}


class CourseLesson(ContractModel):
    title: str = Field(min_length=1)
    objective: str = Field(min_length=1)


class CourseStage(ContractModel):
    title: str = Field(min_length=1)
    lessons: list[CourseLesson] = Field(min_length=1)


class CourseDraft(ContractModel):
    title: str = Field(min_length=1)
    stages: list[CourseStage] = Field(min_length=1)


def checked_course(value: object) -> CourseDraft:
    try:
        course = CourseDraft.model_validate(value)
        texts = [course.title]
        for stage in course.stages:
            texts.append(stage.title)
            for lesson in stage.lessons:
                texts.extend((lesson.title, lesson.objective))
        if any(not text.strip() for text in texts):
            raise ValueError("Course fields must not be blank")
        return course
    except (ValidationError, ValueError):
        raise ApiError(
            503, "generation_unavailable", "Course generation is temporarily unavailable.",
        ) from None


def save_content(connection: Connection, lesson_id: str, blocks: list, assessments: list) -> None:
    connection.executemany(
        "INSERT INTO lesson_blocks (lesson_id, block_id, position, public_json) VALUES (?, ?, ?, ?)",
        [(lesson_id, block.id, index, block.model_dump_json(exclude_none=True))
         for index, block in enumerate(blocks)],
    )
    connection.executemany(
        "INSERT INTO assessment_records (lesson_id, block_id, private_json) VALUES (?, ?, ?)",
        [(lesson_id, record.block_id, record.model_dump_json()) for record in assessments],
    )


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


def map_path(path: Row, lessons: list[Row]) -> LearningPath:
    stages: dict[str, MapStage] = {}
    for lesson in lessons:
        stage_id = lesson["stage_id"]
        if stage_id not in stages:
            stages[stage_id] = MapStage(id=stage_id, title=lesson["stage_title"], lessons=[])
        status = "in_progress" if lesson["status"] == "submitted" else lesson["status"]
        stages[stage_id].lessons.append(MapLesson(id=lesson["id"], title=lesson["title"], status=status))

    progress = progress_for(lessons)
    return LearningPath(
        id=path["id"], title=path["title"], topic=path["topic"],
        current_level=path["current_level"], learning_goal=path["learning_goal"],
        status="completed" if progress.completed_lessons == progress.total_lessons else "active",
        stages=list(stages.values()),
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
    def __init__(self, database_path: Path, engine: LessonEngine) -> None:
        self.database_path = database_path
        self.engine = engine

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
        if not isinstance(self.engine, PublishedEngineCourse):
            raise RuntimeError("Generated courses require an AI engine")
        course = checked_course(self.engine.generate_course_draft(
            topic=topic, goal=request.learning_goal, level=request.current_level,
        ))
        first_stage = course.stages[0]
        first_lesson = first_stage.lessons[0]
        blocks, assessments = self.engine.generate_content(
            topic=topic, goal=request.learning_goal, level=request.current_level,
            course_title=course.title, stage_title=first_stage.title,
            lesson_title=first_lesson.title, lesson_objective=first_lesson.objective,
        )
        path_id = uuid4().hex
        new_token = None
        with connect(self.database_path, write=True) as connection:
            owner = learning_owner(connection, credentials)
            if owner is None:
                owner, new_token = new_guest(connection)
            connection.execute(
                "INSERT INTO learning_paths (id, guest_id, title, topic, current_level, learning_goal) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (path_id, owner, course.title, topic, request.current_level, request.learning_goal),
            )
            for stage_index, stage in enumerate(course.stages):
                stage_id = uuid4().hex
                connection.execute(
                    "INSERT INTO stages (id, path_id, position, title) VALUES (?, ?, ?, ?)",
                    (stage_id, path_id, stage_index, stage.title),
                )
                for lesson_index, lesson in enumerate(stage.lessons):
                    lesson_id = uuid4().hex
                    first = stage_index == 0 and lesson_index == 0
                    connection.execute(
                        "INSERT INTO lessons (id, stage_id, position, title, objective) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (lesson_id, stage_id, lesson_index, lesson.title, lesson.objective),
                    )
                    connection.execute(
                        "INSERT INTO lesson_progress (lesson_id, status) VALUES (?, ?)",
                        (lesson_id, "available" if first else "locked"),
                    )
                    if first:
                        save_content(connection, lesson_id, blocks, assessments)
            response = map_path(require_path(connection, owner, path_id), path_lessons(connection, path_id))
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
        with connect(self.database_path) as connection:
            lesson = owned_lesson(connection, require_learning_owner(connection, credentials), lesson_id)
            if lesson is None or lesson["path_id"] != path_id:
                raise ApiError(404, "lesson_not_found", "Lesson not found.")
            if lesson["status"] == "locked":
                raise ApiError(409, "lesson_locked", "Complete the previous lesson first.")
            if lesson["status"] == "completed":
                raise ApiError(409, "lesson_completed", "This lesson is already completed.")
            context = connection.execute(
                "SELECT lp.topic, lp.learning_goal, lp.current_level, lp.title AS course_title, "
                "s.title AS stage_title, l.title AS lesson_title, l.objective "
                "FROM lessons l JOIN stages s ON s.id = l.stage_id "
                "JOIN learning_paths lp ON lp.id = s.path_id WHERE l.id = ?", (lesson_id,),
            ).fetchone()
            has_blocks = connection.execute(
                "SELECT 1 FROM lesson_blocks WHERE lesson_id = ? LIMIT 1", (lesson_id,),
            ).fetchone() is not None
        content = None
        if not has_blocks:
            if context["objective"] is None or not isinstance(self.engine, PublishedEngineCourse):
                raise ApiError(503, "generation_unavailable", "Course generation is temporarily unavailable.")
            content = self.engine.generate_content(
                topic=context["topic"], goal=context["learning_goal"], level=context["current_level"],
                course_title=context["course_title"], stage_title=context["stage_title"],
                lesson_title=context["lesson_title"], lesson_objective=context["objective"],
            )
        with connect(self.database_path, write=True) as connection:
            lesson = owned_lesson(connection, require_learning_owner(connection, credentials), lesson_id)
            if lesson is None or lesson["path_id"] != path_id:
                raise ApiError(404, "lesson_not_found", "Lesson not found.")
            if lesson["status"] == "locked":
                raise ApiError(409, "lesson_locked", "Complete the previous lesson first.")
            if lesson["status"] == "completed":
                raise ApiError(409, "lesson_completed", "This lesson is already completed.")
            if content is not None and connection.execute(
                "SELECT 1 FROM lesson_blocks WHERE lesson_id = ? LIMIT 1", (lesson_id,),
            ).fetchone() is None:
                save_content(connection, lesson_id, *content)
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
            return result
