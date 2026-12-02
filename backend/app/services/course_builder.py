"""Background construction of AI-generated courses.

The model needs 20–40 seconds for a course outline plus the first lesson, longer than the web
proxy waits for an answer. The request therefore only records the path; this builder fills it in
on a single background worker and keeps the next revealed lessons generated ahead of the learner.
"""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, Lock
from typing import TypeVar
from uuid import uuid4

from pydantic import Field, ValidationError

from app.database.connection import connect
from app.database.learning_store import save_content
from app.models import ContractModel
from app.services.errors import ApiError
from app.services.lesson_engine import LessonEngine
from app.services.published_engine import PublishedEngineCourse

logger = logging.getLogger(__name__)

# One retry covers the model's occasional malformed answer without doubling a long wait twice.
GENERATION_ATTEMPTS = 2
# How long opening a lesson that is still being generated waits before answering
# "lesson_generating"; the page then asks again. Must stay well below nginx's 60-second limit.
LESSON_WAIT_SECONDS = 25
# The map reveals the course in steps of this size; the last lesson of each step is an exam.
LESSONS_PER_STEP = 5
LESSONS_BEFORE_EXAM = LESSONS_PER_STEP - 1

Result = TypeVar("Result")
BackgroundRunner = Callable[[Callable[[], None]], None]


def generation_unavailable() -> ApiError:
    return ApiError(503, "generation_unavailable", "Course generation is temporarily unavailable.")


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
        logger.warning("AI course outline did not match the course schema")
        raise generation_unavailable() from None


def exam_lesson(number: int, covered: list[CourseLesson]) -> CourseLesson:
    titles = ", ".join(f"«{lesson.title}»" for lesson in covered)
    return CourseLesson(
        title=f"Экзамен {number}: проверка пройденного",
        objective=(
            f"Итоговая проверка по урокам {titles}. Кратко повтори ключевые идеи этих уроков "
            "и проверь их понимание заданиями. Новый материал не вводи."
        ),
    )


def with_exams(course: CourseDraft) -> CourseDraft:
    """Make every fifth lesson an exam over the four before it, and end the course with one."""
    stages: list[CourseStage] = []
    since_exam: list[CourseLesson] = []
    exams = 0
    for stage in course.stages:
        lessons: list[CourseLesson] = []
        for lesson in stage.lessons:
            lessons.append(lesson)
            since_exam.append(lesson)
            if len(since_exam) == LESSONS_BEFORE_EXAM:
                exams += 1
                lessons.append(exam_lesson(exams, since_exam))
                since_exam = []
        stages.append(CourseStage(title=stage.title, lessons=lessons))
    if since_exam:
        stages[-1].lessons.append(exam_lesson(exams + 1, since_exam))
    return CourseDraft(title=course.title, stages=stages)


def revealed_count(completed_lessons: int, lesson_window: int | None, total: int) -> int:
    """Lessons shown on the map: the current step, plus the next one once its exam is passed."""
    if lesson_window is None:
        return total
    return min(total, (completed_lessons // lesson_window + 1) * lesson_window)


def with_retries(description: str, generate: Callable[[], Result]) -> Result:
    """Run the generation again on failure; the last attempt's error reaches the caller."""
    for attempt in range(1, GENERATION_ATTEMPTS):
        try:
            return generate()
        except ApiError:
            logger.warning("%s: attempt %s failed, retrying", description, attempt)
    return generate()


class CourseBuilder:
    def __init__(
        self,
        database_path: Path,
        engine: LessonEngine,
        run_in_background: BackgroundRunner | None = None,
    ) -> None:
        self.database_path = database_path
        self.engine = engine
        # One worker per queue: the provider's rate limit is unknown and learners share it for
        # grading. Work a learner is waiting for (a new course, an opened lesson) never queues
        # behind lessons generated ahead for another course.
        self._urgent = ThreadPoolExecutor(max_workers=1, thread_name_prefix="course-urgent")
        self._ahead = ThreadPoolExecutor(max_workers=1, thread_name_prefix="course-ahead")
        self._run_urgent = run_in_background or self._urgent.submit
        self._run_ahead = run_in_background or self._ahead.submit
        self._stopping = Event()
        self._lessons_lock = Lock()
        self._lessons_in_progress: dict[str, Event] = {}

    def shutdown(self) -> None:
        # A model request already sent cannot be interrupted; everything after it is skipped.
        self._stopping.set()
        self._urgent.shutdown(wait=False, cancel_futures=True)
        self._ahead.shutdown(wait=False, cancel_futures=True)

    def _schedule(self, description: str, job: Callable[[], None], *, urgent: bool) -> bool:
        """Queue the job; returns False when the server is shutting down."""
        def logged_job() -> None:
            try:
                job()
            except Exception:
                logger.exception("Background job failed: %s", description)

        run = self._run_urgent if urgent else self._run_ahead
        try:
            run(logged_job)
        except RuntimeError:
            logger.warning("Not queued, the server is shutting down: %s", description)
            return False
        return True

    def start_course(self, path_id: str) -> None:
        self._schedule(f"build course {path_id}", lambda: self._build_course(path_id), urgent=True)

    def resume_unfinished(self) -> None:
        """Restart courses whose build was cut off by a server restart."""
        with connect(self.database_path) as connection:
            rows = connection.execute(
                "SELECT id FROM learning_paths WHERE generation_status = 'generating' "
                "ORDER BY rowid"
            ).fetchall()
        path_ids = [row["id"] for row in rows]
        for path_id in path_ids:
            logger.warning("Resuming interrupted course build %s", path_id)
            self.start_course(path_id)

    def prefetch_revealed_lessons(self, path_id: str) -> None:
        with connect(self.database_path) as connection:
            path = connection.execute(
                "SELECT lesson_window FROM learning_paths WHERE id = ?", (path_id,),
            ).fetchone()
        if path is None or path["lesson_window"] is None:
            return  # Catalog and older courses show every lesson and are stored complete.
        self._schedule(
            f"prefetch lessons of {path_id}", lambda: self._prefetch(path_id), urgent=False,
        )

    def _build_course(self, path_id: str) -> None:
        with connect(self.database_path) as connection:
            path = connection.execute(
                "SELECT topic, learning_goal, current_level, generation_status "
                "FROM learning_paths WHERE id = ?", (path_id,),
            ).fetchone()
        if path is None or path["generation_status"] != "generating":
            return
        engine = self.engine
        if not isinstance(engine, PublishedEngineCourse):
            logger.error("Course %s cannot be built: the AI engine is disabled", path_id)
            self._mark_failed(path_id)
            return
        topic, goal, level = path["topic"], path["learning_goal"], path["current_level"]
        try:
            draft = with_retries(f"Course outline for {path_id}", lambda: checked_course(
                engine.generate_course_draft(topic=topic, goal=goal, level=level),
            ))
            course = with_exams(draft)
            first_stage = course.stages[0]
            first_lesson = first_stage.lessons[0]
            blocks, assessments = with_retries(f"First lesson of {path_id}", lambda: (
                engine.generate_content(
                    topic=topic, goal=goal, level=level, course_title=course.title,
                    stage_title=first_stage.title, lesson_title=first_lesson.title,
                    lesson_objective=first_lesson.objective,
                )
            ))
            self._save_course(path_id, course, blocks, assessments)
        except ApiError:
            self._mark_failed(path_id)
            return
        except Exception:
            self._mark_failed(path_id)
            raise
        self.prefetch_revealed_lessons(path_id)

    def _save_course(
        self, path_id: str, course: CourseDraft, blocks: list, assessments: list,
    ) -> None:
        with connect(self.database_path, write=True) as connection:
            claimed = connection.execute(
                "UPDATE learning_paths SET title = ?, generation_status = 'ready' "
                "WHERE id = ? AND generation_status = 'generating'",
                (course.title, path_id),
            ).rowcount
            if not claimed:
                return  # Another build already finished this course.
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

    def _mark_failed(self, path_id: str) -> None:
        logger.error("Course %s could not be generated; it is marked as failed", path_id)
        with connect(self.database_path, write=True) as connection:
            connection.execute(
                "UPDATE learning_paths SET generation_status = 'failed' "
                "WHERE id = ? AND generation_status = 'generating'", (path_id,),
            )

    def _prefetch(self, path_id: str) -> None:
        for lesson_id in self._revealed_lessons_without_content(path_id):
            if self._stopping.is_set():
                return  # Missing lessons are generated when they are opened.
            finished = self._claim(lesson_id)
            if finished is None:
                continue  # A learner opened it and its generation is already queued.
            try:
                self._generate_claimed(lesson_id, finished)
            except ApiError:
                # The learner can still open the lesson; that queues a new attempt.
                return

    def _revealed_lessons_without_content(self, path_id: str) -> list[str]:
        with connect(self.database_path) as connection:
            path = connection.execute(
                "SELECT lesson_window FROM learning_paths WHERE id = ?", (path_id,),
            ).fetchone()
            if path is None or path["lesson_window"] is None:
                return []
            lessons = connection.execute(
                "SELECT l.id, p.status, l.objective, "
                "EXISTS (SELECT 1 FROM lesson_blocks b WHERE b.lesson_id = l.id) AS has_content "
                "FROM stages s JOIN lessons l ON l.stage_id = s.id "
                "JOIN lesson_progress p ON p.lesson_id = l.id "
                "WHERE s.path_id = ? ORDER BY s.position, l.position", (path_id,),
            ).fetchall()
        completed = sum(lesson["status"] == "completed" for lesson in lessons)
        revealed = lessons[:revealed_count(completed, path["lesson_window"], len(lessons))]
        return [
            lesson["id"] for lesson in revealed
            if not lesson["has_content"] and lesson["objective"] is not None
        ]

    def wait_for_lesson(self, lesson_id: str) -> bool:
        """Queue the lesson's generation unless it runs already, and wait for it briefly.

        Returns True once the lesson has content and False while it is still being generated.
        The wait is bounded so that the learner's request never outlives the web proxy, however
        slow the model is. A generation that ended without a lesson raises
        generation_unavailable, so the page shows an error instead of waiting forever.
        """
        if self._has_content(lesson_id):
            return True
        finished = self._claim(lesson_id)
        if finished is not None:
            queued = self._schedule(
                f"generate lesson {lesson_id}",
                lambda: self._generate_claimed(lesson_id, finished),
                urgent=True,
            )
            if not queued:
                self._release(lesson_id, finished)
                raise generation_unavailable()
        else:
            with self._lessons_lock:
                finished = self._lessons_in_progress.get(lesson_id)
        if finished is not None and not finished.wait(LESSON_WAIT_SECONDS):
            return False
        if self._has_content(lesson_id):
            return True
        raise generation_unavailable()

    def _claim(self, lesson_id: str) -> Event | None:
        """Mark the lesson as being generated; None when a generation is already under way."""
        with self._lessons_lock:
            if lesson_id in self._lessons_in_progress:
                return None
            finished = self._lessons_in_progress[lesson_id] = Event()
            return finished

    def _release(self, lesson_id: str, finished: Event) -> None:
        with self._lessons_lock:
            del self._lessons_in_progress[lesson_id]
        finished.set()

    def _generate_claimed(self, lesson_id: str, finished: Event) -> None:
        try:
            if not self._has_content(lesson_id):
                self._generate_lesson(lesson_id)
        finally:
            self._release(lesson_id, finished)

    def _has_content(self, lesson_id: str) -> bool:
        with connect(self.database_path) as connection:
            return connection.execute(
                "SELECT 1 FROM lesson_blocks WHERE lesson_id = ? LIMIT 1", (lesson_id,),
            ).fetchone() is not None

    def _generate_lesson(self, lesson_id: str) -> None:
        engine = self.engine
        with connect(self.database_path) as connection:
            context = connection.execute(
                "SELECT lp.topic, lp.learning_goal, lp.current_level, lp.title AS course_title, "
                "s.title AS stage_title, l.title AS lesson_title, l.objective "
                "FROM lessons l JOIN stages s ON s.id = l.stage_id "
                "JOIN learning_paths lp ON lp.id = s.path_id WHERE l.id = ?", (lesson_id,),
            ).fetchone()
        can_generate = (
            context is not None
            and context["objective"] is not None
            and isinstance(engine, PublishedEngineCourse)
        )
        if not can_generate:
            raise generation_unavailable()
        blocks, assessments = with_retries(f"Lesson {lesson_id}", lambda: engine.generate_content(
            topic=context["topic"], goal=context["learning_goal"], level=context["current_level"],
            course_title=context["course_title"], stage_title=context["stage_title"],
            lesson_title=context["lesson_title"], lesson_objective=context["objective"],
        ))
        with connect(self.database_path, write=True) as connection:
            if connection.execute(
                "SELECT 1 FROM lesson_blocks WHERE lesson_id = ? LIMIT 1", (lesson_id,),
            ).fetchone() is None:
                save_content(connection, lesson_id, blocks, assessments)
