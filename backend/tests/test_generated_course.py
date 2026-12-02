import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import connect
from app.main import create_app
from app.services.course_builder import LESSONS_PER_STEP, CourseBuilder
from app.services.errors import ApiError
from app.services.published_engine import (
    PublishedEngineCourse, find_engine_dir, load_published_module,
)

ANSWERS = {"answers": [
    {"block_id": "choice", "value": {"option_id": "a"}},
    {"block_id": "text", "value": {"text": "Answer"}},
    {"block_id": "practice", "value": {"text": "Answer"}},
]}
RUBRIC = {"rubric": "Secret rubric"}
LESSON = {
    "blocks": [
        {"id": "theory", "type": "theory", "content": {"format": "markdown", "body": "Theory"}},
        {"id": "choice", "type": "multiple_choice", "content": {
            "prompt": "Choose", "options": [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}],
        }},
        {"id": "text", "type": "text_input", "content": {"prompt": "Explain"}},
        {"id": "practice", "type": "practice", "content": {"prompt": "Practise"}},
    ],
    "assessments": [
        {"block_id": "choice", "evaluation_mode": "choice", "criteria": {"expected": "a"}},
        {"block_id": "text", "evaluation_mode": "semantic", "criteria": RUBRIC},
        {"block_id": "practice", "evaluation_mode": "semantic", "criteria": RUBRIC},
    ],
}


def outline(lesson_count: int) -> dict:
    """Two stages: the first holds three lessons, the second the rest."""
    lessons = [
        {"title": f"Lesson {number}", "objective": f"Objective {number}"}
        for number in range(1, lesson_count + 1)
    ]
    return {"title": "Course", "stages": [
        {"title": "Stage A", "lessons": lessons[:3]},
        {"title": "Stage B", "lessons": lessons[3:]},
    ]}


class Provider:
    """Fake model: answers outlines, lessons and grading, failing the requested calls."""

    def __init__(self, error):
        self.error = error
        self.calls = []
        self.lesson_count = 6
        self.failing_calls: set[int] = set()
        self.invalid_calls: set[int] = set()
        self.release_lesson: dict[str, Event] = {}

    async def generate(self, *, system_prompt, user_data, max_output_tokens):
        data = json.loads(user_data)
        self.calls.append(data)
        number = len(self.calls)
        if number in self.failing_calls:
            raise self.error("private provider information")
        if number in self.invalid_calls:
            return '{"invalid": true}'
        if "lesson_objective" in data:
            gate = self.release_lesson.get(data["lesson_objective"])
            if gate is not None:
                gate.wait(5)
            return json.dumps(LESSON)
        if "topic" in data:
            return json.dumps(outline(self.lesson_count))
        return '{"is_correct": true}'

    def lesson_objectives(self) -> list[str]:
        return [call["lesson_objective"] for call in self.calls if "lesson_objective" in call]


class QueuedRunner:
    """Holds background jobs until the test runs them, so each stage can be observed."""

    def __init__(self):
        self.jobs = []

    def __call__(self, job):
        self.jobs.append(job)

    def run_all(self):
        while self.jobs:
            self.jobs.pop(0)()


class GeneratedCourseTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.settings = Settings(Path(root) / "test.sqlite3")
        engine_dir = find_engine_dir()
        module = load_published_module(engine_dir)
        self.provider = Provider(module.ProviderError)
        lesson_file = engine_dir / "python_first_lesson.blocks.json"
        self.engine = PublishedEngineCourse(module, self.provider, lesson_file)
        self.runner = QueuedRunner()
        self.client = self.enterContext(TestClient(
            create_app(self.settings, engine=self.engine, run_in_background=self.runner),
        ))

    def create(self, topic="Astronomy"):
        response = self.client.post("/api/v1/learning-paths", json={
            "custom_topic": topic, "current_level": "intermediate", "learning_goal": "My goal",
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def get_path(self, path_id):
        response = self.client.get(f"/api/v1/learning-paths/{path_id}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def lessons(self, path):
        return [lesson for stage in path["stages"] for lesson in stage["lessons"]]

    def count(self, table):
        with connect(self.settings.database_path) as connection:
            return connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def pass_lesson(self, path_id, lesson_id):
        started = self.client.post(f"/api/v1/learning-paths/{path_id}/lessons/{lesson_id}/start")
        self.assertEqual(started.status_code, 200, started.text)
        result = self.client.post(f"/api/v1/lessons/{lesson_id}/submissions", json=ANSWERS)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["status"], "completed")

    def test_course_is_answered_at_once_and_generated_in_background(self):
        for topic in ("Продвинутый Python", "История музыки", "Астрономия"):
            with self.subTest(topic=topic):
                self.provider.calls.clear()
                path = self.create(topic)
                self.assertEqual(path["status"], "generating")
                self.assertEqual(path["stages"], [])
                self.assertEqual(self.provider.calls, [])
                self.assertEqual(self.get_path(path["id"])["status"], "generating")

                self.runner.run_all()
                ready = self.get_path(path["id"])
                self.assertEqual(ready["status"], "active")
                self.assertEqual(ready["title"], "Course")
                self.assertEqual(self.provider.calls[0], {
                    "topic": topic, "goal": "My goal", "level": "intermediate",
                })
                first = self.lessons(ready)[0]
                self.assertEqual(first["status"], "available")
                base = f"/api/v1/learning-paths/{path['id']}"
                lesson = self.client.post(f"{base}/lessons/{first['id']}/start")
                self.assertEqual(lesson.status_code, 200)
                self.assertNotIn("Secret rubric", lesson.text)
                self.assertNotIn("expected", lesson.text)

    def test_map_reveals_five_lessons_and_every_fifth_is_an_exam(self):
        path = self.create()
        self.runner.run_all()
        ready = self.get_path(path["id"])
        revealed = self.lessons(ready)
        # Six outline lessons become 4 + exam + 2 + final exam; only the first step is shown.
        self.assertEqual([lesson["title"] for lesson in revealed], [
            "Lesson 1", "Lesson 2", "Lesson 3", "Lesson 4", "Экзамен 1: проверка пройденного",
        ])
        self.assertEqual([stage["title"] for stage in ready["stages"]], ["Stage A", "Stage B"])
        progress = self.client.get(f"/api/v1/learning-paths/{path['id']}/progress").json()
        self.assertEqual(progress, {"completed_lessons": 0, "total_lessons": 8})
        # The first step is generated ahead; lessons beyond it are not.
        self.assertEqual(self.provider.lesson_objectives()[:4], [
            "Objective 1", "Objective 2", "Objective 3", "Objective 4",
        ])
        exam_objective = self.provider.lesson_objectives()[4]
        self.assertIn("«Lesson 1», «Lesson 2», «Lesson 3», «Lesson 4»", exam_objective)
        self.assertEqual(len(self.provider.lesson_objectives()), LESSONS_PER_STEP)

        for lesson in revealed[:-1]:
            self.pass_lesson(path["id"], lesson["id"])
            self.runner.run_all()
        self.assertEqual(len(self.lessons(self.get_path(path["id"]))), LESSONS_PER_STEP)

        self.pass_lesson(path["id"], revealed[-1]["id"])
        self.runner.run_all()
        after_exam = self.lessons(self.get_path(path["id"]))
        self.assertEqual([lesson["title"] for lesson in after_exam[LESSONS_PER_STEP:]], [
            "Lesson 5", "Lesson 6", "Экзамен 2: проверка пройденного",
        ])
        self.assertEqual(after_exam[LESSONS_PER_STEP]["status"], "available")
        self.assertEqual(self.provider.lesson_objectives()[5:7], ["Objective 5", "Objective 6"])
        self.assertEqual(len(self.provider.lesson_objectives()), 8)

    def test_one_failed_model_answer_is_retried(self):
        for failing in ({1}, {2}, set()):
            with self.subTest(failing=failing):
                self.provider.calls.clear()
                self.provider.failing_calls = failing
                path = self.create()
                self.runner.run_all()
                self.assertEqual(self.get_path(path["id"])["status"], "active")

    def test_repeated_failures_mark_the_course_failed_and_save_no_content(self):
        cases = {"outline": ({1, 2}, set()), "invalid outline": (set(), {1, 2}),
                 "first lesson": ({2, 3}, set()), "invalid first lesson": (set(), {2, 3})}
        for name, (failing, invalid) in cases.items():
            with self.subTest(name):
                self.provider.calls.clear()
                self.provider.failing_calls, self.provider.invalid_calls = failing, invalid
                path = self.create()
                self.runner.run_all()
                failed = self.get_path(path["id"])
                self.assertEqual(failed["status"], "failed")
                self.assertEqual(failed["stages"], [])
                for table in ("stages", "lessons", "lesson_blocks", "assessment_records"):
                    self.assertEqual(self.count(table), 0, table)

    def test_storage_failure_marks_the_course_failed(self):
        with connect(self.settings.database_path, write=True) as connection:
            connection.execute(
                "CREATE TRIGGER reject_assessment BEFORE INSERT ON assessment_records "
                "BEGIN SELECT RAISE(ABORT, 'rejected'); END"
            )
        path = self.create()
        with self.assertLogs("app.services.course_builder", "ERROR"):
            self.runner.run_all()
        self.assertEqual(self.get_path(path["id"])["status"], "failed")
        for table in ("stages", "lessons", "lesson_blocks"):
            self.assertEqual(self.count(table), 0, table)

    def test_build_interrupted_by_restart_resumes_on_startup(self):
        path = self.create()
        self.assertEqual(len(self.runner.jobs), 1)
        self.runner.jobs.clear()  # The process stopped before the worker ran.

        restarted = QueuedRunner()
        app = create_app(self.settings, engine=self.engine, run_in_background=restarted)
        with TestClient(app, cookies=self.client.cookies) as client:
            restarted.run_all()
            resumed = client.get(f"/api/v1/learning-paths/{path['id']}").json()
        self.assertEqual(resumed["status"], "active")
        self.assertEqual(len(self.lessons(resumed)), LESSONS_PER_STEP)

    def test_opening_a_lesson_being_generated_waits_instead_of_generating_twice(self):
        path = self.create()
        builder = self.client.app.state.learning_service.builder
        self.provider.release_lesson["Objective 2"] = Event()
        build = Thread(target=self.runner.run_all)
        build.start()
        for _ in range(500):
            if "Objective 2" in self.provider.lesson_objectives():
                break
            build.join(0.01)
        self.assertIn("Objective 2", self.provider.lesson_objectives())
        second = self.lessons(self.get_path(path["id"]))[1]["id"]
        opened = []
        opening = Thread(target=lambda: opened.append(builder.wait_for_lesson(second)))
        opening.start()
        opening.join(0.2)
        self.assertTrue(opening.is_alive(), "the learner should wait for the running generation")
        self.provider.release_lesson["Objective 2"].set()
        opening.join(5)
        build.join(5)
        self.assertEqual(opened, [True])
        self.assertEqual(self.provider.lesson_objectives().count("Objective 2"), 1)
        self.assertEqual(self.count("lesson_blocks"), LESSONS_PER_STEP * len(LESSON["blocks"]))

    def test_lesson_not_ready_yet_answers_lesson_generating_and_is_queued(self):
        # Both attempts for lesson 2 fail during prefetch, so it is still empty when opened.
        self.provider.failing_calls = {3, 4}
        path = self.create()
        self.runner.run_all()
        first, second = self.lessons(self.get_path(path["id"]))[:2]
        self.pass_lesson(path["id"], first["id"])
        start_second = f"/api/v1/learning-paths/{path['id']}/lessons/{second['id']}/start"
        with patch("app.services.course_builder.LESSON_WAIT_SECONDS", 0.05):
            waiting = self.client.post(start_second)
        self.assertEqual(waiting.status_code, 503)
        self.assertEqual(waiting.json()["error"]["code"], "lesson_generating")

        self.runner.run_all()
        opened = self.client.post(start_second)
        self.assertEqual(opened.status_code, 200, opened.text)
        self.assertEqual(self.provider.lesson_objectives().count("Objective 2"), 3)

    def test_failed_lesson_generation_is_reported_instead_of_waiting_forever(self):
        self.provider.failing_calls = {3, 4}
        path = self.create()
        self.runner.run_all()
        first, second = self.lessons(self.get_path(path["id"]))[:2]
        self.pass_lesson(path["id"], first["id"])  # Its queued prefetch is deliberately not run.
        calls_before = len(self.provider.calls)
        self.provider.failing_calls = set(range(calls_before + 1, calls_before + 3))
        inline = CourseBuilder(self.settings.database_path, self.engine, lambda job: job())
        with self.assertRaises(ApiError) as raised:
            inline.wait_for_lesson(second["id"])
        self.assertEqual(raised.exception.code, "generation_unavailable")
        self.assertEqual(len(self.provider.calls), calls_before + 2)

    def test_catalog_directions_create_courses_with_selected_topic(self):
        catalog = self.client.get("/api/v1/directions").json()["directions"]
        expected = {
            "english": "Английский язык",
            "neural-networks": "Работа с нейросетями",
            "exam-preparation": "Подготовка к экзамену",
        }
        self.assertEqual({item["id"]: item["title"] for item in catalog[1:]}, expected)
        for direction_id, topic in expected.items():
            with self.subTest(direction=direction_id):
                before = len(self.provider.calls)
                result = self.client.post("/api/v1/learning-paths", json={
                    "direction_id": direction_id, "current_level": "beginner",
                    "learning_goal": "Освоить основы",
                })
                self.assertEqual(result.status_code, 201, result.text)
                self.assertEqual(result.json()["topic"], topic)
                self.assertEqual(result.json()["status"], "active")
                lessons = sum(len(stage["lessons"]) for stage in result.json()["stages"])
                self.assertEqual(lessons, 10)
                self.assertEqual(len(self.provider.calls), before)

    def test_unknown_specialization_is_rejected(self):
        response = self.client.post("/api/v1/learning-paths", json={
            "direction_id": "english", "specialization_id": "missing",
            "current_level": "beginner", "learning_goal": "Learn",
        })
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.provider.calls, [])
