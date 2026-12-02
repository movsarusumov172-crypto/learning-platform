import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import connect
from app.main import create_app
from app.services.published_engine import PublishedEngineCourse, find_engine_dir, load_published_module
from app.services.lesson_engine import LessonContext
from app.services.learning import save_content

CREATE_PATH = {"direction_id": "programming", "current_level": "beginner", "learning_goal": "Learn Python"}
ANSWERS = {"answers": [
    {"block_id": "intro-output-choice", "value": {"option_id": "a"}},
    {"block_id": "intro-order-choice", "value": {"option_id": "b"}},
    {"block_id": "intro-explain", "value": {"text": "Выводит приветствие на экран."}},
    {"block_id": "intro-practice", "value": {"text": "print('Привет')\nprint('Python')"}},
]}


class TestProvider:
    def __init__(self, error: type[Exception]) -> None:
        self.error = error
        self.calls: list[dict[str, str]] = []
        self.fail = False

    async def generate(self, *, system_prompt: str, user_data: str, max_output_tokens: int) -> str:
        self.calls.append(json.loads(user_data))
        if self.fail:
            raise self.error("provider detail must stay private")
        return '{"is_correct": true}'


class PublishedEngineTests(TestCase):
    def setUp(self) -> None:
        engine_dir = find_engine_dir()
        if not (engine_dir / "engine.py").is_file():
            self.skipTest("Published AI Engine worktree or colocated source is required")
        root = self.enterContext(TemporaryDirectory())
        self.settings = Settings(Path(root) / "learning.sqlite3")
        module = load_published_module(engine_dir)
        self.provider = TestProvider(module.ProviderError)
        self.engine = PublishedEngineCourse(module, self.provider, engine_dir / "python_first_lesson.blocks.json")

    def open_introduction(self, client: TestClient) -> tuple[str, str, str]:
        created = client.post("/api/v1/learning-paths", json=CREATE_PATH)
        self.assertEqual(created.status_code, 201)
        path = created.json()
        stage = path["stages"][0]
        self.assertEqual(sum(len(item["lessons"]) for item in path["stages"]), 10)
        first, next_lesson = stage["lessons"][:2]
        blocks, assessments = self.engine.generate_lesson(
            LessonContext("programming-intro", "Python", "beginner", "Learn Python")
        )
        with connect(self.settings.database_path, write=True) as connection:
            connection.execute("DELETE FROM assessment_records WHERE lesson_id = ?", (first["id"],))
            connection.execute("DELETE FROM lesson_blocks WHERE lesson_id = ?", (first["id"],))
            save_content(connection, first["id"], blocks, assessments)
        base = f"/api/v1/learning-paths/{path['id']}"
        lesson = client.post(f"{base}/lessons/{first['id']}/start").json()
        self.assertEqual(lesson["contract_version"], "1.0")
        self.assertEqual(lesson["blocks"], self.engine.module.validate_public_blocks_json(
            (find_engine_dir() / "python_first_lesson.blocks.json").read_text(encoding="utf-8"),
        ))
        return f"/api/v1/lessons/{first['id']}/submissions", base, next_lesson["id"]

    def test_published_python_lesson_grades_only_open_answers_with_ai(self) -> None:
        with TestClient(create_app(self.settings, engine=self.engine)) as client:
            submission, base, next_id = self.open_introduction(client)
            response = client.post(submission, json=ANSWERS)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["score"], {"value": 4, "maximum": 4})
            self.assertEqual(response.json()["status"], "completed")
            self.assertEqual(len(self.provider.calls), 2)
            for call in self.provider.calls:
                self.assertEqual(set(call), {"question", "answer", "criteria"})
                self.assertNotIn(call["criteria"], response.text)
            self.assertEqual(client.post(submission, json=ANSWERS).json(), response.json())
            self.assertEqual(len(self.provider.calls), 2)
            self.assertEqual(client.post(f"{base}/lessons/{next_id}/start").status_code, 200)

    def test_ai_failure_keeps_progress_unchanged_and_can_be_retried(self) -> None:
        with TestClient(create_app(self.settings, engine=self.engine)) as client:
            submission, base, next_id = self.open_introduction(client)
            self.provider.fail = True
            failed = client.post(submission, json=ANSWERS)
            self.assertEqual(failed.status_code, 503)
            self.assertEqual(failed.json()["error"]["code"], "assessment_unavailable")
            self.assertNotIn("provider detail", failed.text)
            self.assertEqual(client.get(f"{base}/progress").json()["completed_lessons"], 0)
            self.assertEqual(client.post(f"{base}/lessons/{next_id}/start").status_code, 409)
            with connect(self.settings.database_path) as connection:
                self.assertEqual(connection.execute("SELECT count(*) FROM attempts").fetchone()[0], 0)
            self.provider.fail = False
            self.assertEqual(client.post(submission, json=ANSWERS).json()["status"], "completed")

    def test_external_grading_does_not_hold_a_sqlite_transaction(self) -> None:
        original = self.provider.generate

        async def check_database_write(**kwargs) -> str:
            with connect(self.settings.database_path, write=True) as connection:
                # The commit must succeed while the provider call is still in progress.
                connection.execute("UPDATE guest_sessions SET expires_at = expires_at")
            return await original(**kwargs)

        with TestClient(create_app(self.settings, engine=self.engine)) as client:
            submission, _, _ = self.open_introduction(client)
            with patch.object(self.provider, "generate", side_effect=check_database_write) as grading:
                self.assertEqual(client.post(submission, json=ANSWERS).status_code, 200)
                self.assertEqual(grading.await_count, 2)
