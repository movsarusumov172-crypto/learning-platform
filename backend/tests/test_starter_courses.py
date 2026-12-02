import json
import os
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.ai_engine.catalog import DIFFICULTIES, DIRECTIONS, LEVELS, load_program
from app.config import Settings
from app.database.connection import connect
from app.main import create_app
from app.services.published_engine import (
    PublishedEngineCourse,
    find_engine_dir,
    load_published_module,
)


class AssessmentProvider:
    """Test double for transport and persistence, not a real correctness evaluator."""

    def __init__(self, error: type[Exception]) -> None:
        self.error = error
        self.fail = False
        self.calls: list[dict[str, str]] = []

    async def generate(self, *, system_prompt: str, user_data: str, max_output_tokens: int) -> str:
        data = json.loads(user_data)
        self.calls.append(data)
        if self.fail:
            raise self.error("test provider unavailable")
        return json.dumps({"is_correct": data["answer"] == "correct"})


def answers_for(lesson: dict, text: str = "correct") -> dict:
    return {"answers": [
        {"block_id": block["id"], "value": {"text": text}}
        for block in lesson["blocks"]
        if block["type"] in {"practice", "text_input"}
    ]}


def map_lessons(path: dict) -> list[dict]:
    return [lesson for stage in path["stages"] for lesson in stage["lessons"]]


class StarterCourseTests(TestCase):
    def setUp(self) -> None:
        # This test grades 360 fixture answers; the provider limiter has separate unit tests.
        self.enterContext(patch.dict(os.environ, {"LEARNING_AI_REQUESTS_PER_MINUTE": "10000"}))
        directory = Path(self.enterContext(TemporaryDirectory()))
        self.database = directory / "catalog.sqlite3"
        self.settings = Settings(self.database)
        source = find_engine_dir()
        module = load_published_module(source)
        self.provider = AssessmentProvider(module.ProviderError)
        self.engine = PublishedEngineCourse(
            module, self.provider, source / "python_first_lesson.blocks.json"
        )
        self.client = self.enterContext(TestClient(create_app(self.settings, engine=self.engine)))

    def create_path(self, direction: str, level: str) -> dict:
        response = self.client.post("/api/v1/learning-paths", json={
            "direction_id": direction, "current_level": level, "learning_goal": "Освоить тему",
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_twelve_programs_persist_and_complete_through_ai_interface(self) -> None:
        for direction, level in product(DIRECTIONS, LEVELS):
            with self.subTest(direction=direction, level=level):
                self._complete_program(direction, level)

    def _complete_program(self, direction: str, level: str) -> None:
        path = self.create_path(direction, level)
        self.assertEqual(path["current_level"], level)
        self.assertEqual(len(path["stages"]), 5)
        lessons = map_lessons(path)
        program = load_program(direction, level)
        self.assertEqual(
            [lesson["title"] for lesson in lessons],
            [lesson.title for stage in program.stages for lesson in stage.lessons],
        )
        self.assertEqual([lesson["status"] for lesson in lessons], ["available", *["locked"] * 9])
        base = f"/api/v1/learning-paths/{path['id']}"
        for index, lesson in enumerate(lessons):
            opened = self.client.post(f"{base}/lessons/{lesson['id']}/start")
            self.assertEqual(opened.status_code, 200, opened.text)
            public = opened.json()
            self.assertEqual(public["path_id"], path["id"])
            self.assertEqual(public["id"], lesson["id"])
            self.assertEqual(sum(block["type"] == "code" for block in public["blocks"]), 3)
            result = self.client.post(
                f"/api/v1/lessons/{lesson['id']}/submissions", json=answers_for(public)
            )
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["status"], "completed")
            self.assertEqual(result.json()["progress"]["completed_lessons"], index + 1)
        self.assertEqual(self.client.get(base).json()["status"], "completed")

    def test_diagnostics_use_both_level_and_difficulty(self) -> None:
        for direction, level in product(DIRECTIONS, LEVELS):
            path = self.create_path(direction, level)
            for difficulty in DIFFICULTIES:
                self._complete_diagnostics(path, difficulty)

    def _complete_diagnostics(self, path: dict, difficulty: str) -> None:
        base = f"/api/v1/learning-paths/{path['id']}/diagnostics"
        prompts: set[str] = set()
        for variant in range(1, 4):
            response = self.client.post(base, json={"level": difficulty})
            self.assertEqual(response.status_code, 200, response.text)
            lesson = response.json()
            self.assertEqual(len(lesson["blocks"]), 7)
            self.assertEqual(self.client.post(base, json={"level": difficulty}).json(), lesson)
            expected_type = "text_input" if difficulty == "easy" else "practice"
            self.assertTrue(all(block["type"] == expected_type for block in lesson["blocks"]))
            prompts.update(block["content"]["prompt"] for block in lesson["blocks"])
            result = self.client.post(
                f"{base}/{lesson['id']}/submissions", json=answers_for(lesson)
            )
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["lesson_number"], variant)
            self.assertEqual(result.json()["incorrect_count"], 0)
        self.assertEqual(len(prompts), 21)
        self.assertEqual(self.client.post(base, json={"level": difficulty}).status_code, 409)

    def test_wrong_retry_replay_stage_boundary_and_restart(self) -> None:
        path = self.create_path("programming", "intermediate")
        lessons = map_lessons(path)
        base = f"/api/v1/learning-paths/{path['id']}"
        first = self.client.post(f"{base}/lessons/{lessons[0]['id']}/start").json()
        submit = f"/api/v1/lessons/{first['id']}/submissions"
        wrong = self.client.post(submit, json=answers_for(first, "wrong"))
        self.assertEqual(wrong.json()["status"], "submitted")
        locked = self.client.post(f"{base}/lessons/{lessons[1]['id']}/start")
        self.assertEqual(locked.status_code, 409)
        passed = self.client.post(submit, json=answers_for(first))
        self.assertEqual(passed.json()["status"], "completed")
        count = len(self.provider.calls)
        self.assertEqual(self.client.post(submit, json=answers_for(first)).json(), passed.json())
        self.assertEqual(len(self.provider.calls), count)
        with TestClient(create_app(self.settings, engine=self.engine)) as restarted:
            restarted.cookies.update(self.client.cookies)
            second = restarted.post(f"{base}/lessons/{lessons[1]['id']}/start").json()
            result = restarted.post(
                f"/api/v1/lessons/{second['id']}/submissions", json=answers_for(second)
            )
            self.assertEqual(result.json()["progress"]["completed_lessons"], 2)
            states = map_lessons(restarted.get(base).json())
            self.assertEqual(states[2]["status"], "available")
            self.assertEqual(states[3]["status"], "locked")

    def test_provider_failure_does_not_save_attempt_or_progress(self) -> None:
        path = self.create_path("english", "intermediate")
        first = map_lessons(path)[0]
        base = f"/api/v1/learning-paths/{path['id']}"
        lesson = self.client.post(f"{base}/lessons/{first['id']}/start").json()
        self.provider.fail = True
        response = self.client.post(
            f"/api/v1/lessons/{first['id']}/submissions", json=answers_for(lesson)
        )
        self.assertEqual(response.status_code, 503)
        diagnostic = self.client.post(base + "/diagnostics", json={"level": "normal"}).json()
        response = self.client.post(
            f"{base}/diagnostics/{diagnostic['id']}/submissions", json=answers_for(diagnostic)
        )
        self.assertEqual(response.status_code, 503)
        with connect(self.database) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM attempts").fetchone()[0], 0)
            self.assertEqual(
                connection.execute("SELECT count(*) FROM diagnostic_attempts").fetchone()[0], 0
            )
        self.assertEqual(self.client.get(base + "/progress").json()["completed_lessons"], 0)

    def test_courses_remain_readable_without_ai_and_grading_fails_explicitly(self) -> None:
        with TestClient(create_app(self.settings)) as offline:
            response = offline.post("/api/v1/learning-paths", json={
                "direction_id": "english", "current_level": "beginner", "learning_goal": "Учиться",
            })
            path = response.json()
            first = map_lessons(path)[0]
            lesson = offline.post(
                f"/api/v1/learning-paths/{path['id']}/lessons/{first['id']}/start"
            ).json()
            result = offline.post(
                f"/api/v1/lessons/{first['id']}/submissions", json=answers_for(lesson)
            )
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json()["error"]["code"], "assessment_unavailable")

    def test_catalog_creation_rolls_back_all_stages_on_storage_failure(self) -> None:
        with patch("app.services.learning.save_content", side_effect=RuntimeError("write failed")):
            with TestClient(
                create_app(self.settings, engine=self.engine), raise_server_exceptions=False
            ) as failing:
                response = failing.post("/api/v1/learning-paths", json={
                    "direction_id": "programming", "current_level": "beginner",
                    "learning_goal": "Учиться",
                })
                self.assertEqual(response.status_code, 500)
        with connect(self.database) as connection:
            paths = connection.execute("SELECT count(*) FROM learning_paths").fetchone()[0]
            self.assertEqual(paths, 0)
            self.assertEqual(connection.execute("SELECT count(*) FROM stages").fetchone()[0], 0)

    def test_recognized_custom_topics_select_the_level_specific_catalog(self) -> None:
        for topic in ("Python", "Английский язык", "Разговорный английский"):
            response = self.client.post("/api/v1/learning-paths", json={
                "custom_topic": topic, "current_level": "advanced", "learning_goal": "Углубиться",
            })
            self.assertEqual(response.status_code, 201, response.text)
            self.assertEqual(len(response.json()["stages"]), 5)
            self.assertEqual(len(map_lessons(response.json())), 10)
