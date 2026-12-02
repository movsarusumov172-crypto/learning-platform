from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import connect
from app.main import create_app
from app.services.published_engine import (
    PublishedEngineCourse,
    find_engine_dir,
    load_published_module,
)
from test_starter_courses import AssessmentProvider, answers_for, map_lessons


class RequiredDiagnosticTests(TestCase):
    def setUp(self) -> None:
        root = Path(self.enterContext(TemporaryDirectory()))
        self.settings = Settings(root / "required.sqlite3")
        source = find_engine_dir()
        module = load_published_module(source)
        self.provider = AssessmentProvider(module.ProviderError)
        engine = PublishedEngineCourse(
            module, self.provider, source / "python_first_lesson.blocks.json"
        )
        self.app = create_app(self.settings, engine=engine)
        self.client = self.enterContext(TestClient(self.app))

    def create_path(self, difficulty: str = "normal") -> dict:
        level = {"easy": "beginner", "normal": "intermediate", "hard": "advanced"}[difficulty]
        response = self.client.post("/api/v1/learning-paths", json={
            "direction_id": "programming", "current_level": level,
            "diagnostic_level": difficulty, "learning_goal": "Самостоятельно решать задачи",
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def url(self, path: dict) -> str:
        return f"/api/v1/learning-paths/{path['id']}/diagnostics"

    def open_test(self, path: dict, level: str = "normal") -> dict:
        response = self.client.post(self.url(path), json={"level": level})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def unknown_answers(self, lesson: dict) -> dict:
        return {"answers": [
            {"block_id": block["id"], "value": {"unknown": True}} for block in lesson["blocks"]
        ]}

    def complete_test(self, path: dict, *, level: str = "normal", unknown: bool = False) -> dict:
        lesson = self.open_test(path, level)
        answers = self.unknown_answers(lesson) if unknown else answers_for(lesson)
        target = self.url(path) + f"/{lesson['id']}"
        response = self.client.post(target + "/submissions", json=answers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "in_progress")
        completed = self.client.post(target + "/complete", json={})
        self.assertEqual(completed.status_code, 200, completed.text)
        return completed.json()

    def test_three_explicit_completions_unlock_ordinary_lessons(self) -> None:
        path = self.create_path()
        first = map_lessons(path)[0]
        start = f"/api/v1/learning-paths/{path['id']}/lessons/{first['id']}/start"
        self.assertEqual(self.client.post(start).status_code, 409)
        for number in range(1, 4):
            result = self.complete_test(path)
            self.assertEqual(result["lesson_number"], number)
            state = self.client.get(self.url(path) + "/state").json()
            self.assertEqual(state["completed_lessons"], number)
            self.assertEqual(state["lesson_access"], number == 3)
        self.assertEqual(state["status"], "completed")
        self.assertEqual(self.client.post(start).status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/v1/learning-paths/{path['id']}/progress").json(),
            {"completed_lessons": 0, "total_lessons": 10},
        )

    def test_unknown_answers_skip_ai_and_preserve_earlier_errors_after_retry(self) -> None:
        path = self.create_path()
        lesson = self.open_test(path)
        target = self.url(path) + f"/{lesson['id']}"
        unknown = self.unknown_answers(lesson)
        first = self.client.post(target + "/submissions", json=unknown)
        self.assertEqual(first.json()["incorrect_count"], 7)
        self.assertEqual(self.provider.calls, [])
        replay = self.client.post(target + "/submissions", json=unknown)
        self.assertEqual(replay.json(), first.json())
        retried = self.client.post(target + "/submissions", json=answers_for(lesson))
        self.assertTrue(all(result["is_correct"] for result in retried.json()["results"]))
        self.assertEqual(retried.json()["incorrect_count"], 7)
        self.assertEqual(self.client.get(self.url(path) + "/state").json()["completed_lessons"], 0)
        completed = self.client.post(target + "/complete", json={})
        self.assertEqual(completed.json()["incorrect_count"], 7)
        self.assertEqual(self.client.post(target + "/complete", json={}).json(), completed.json())
        changed = answers_for(lesson, "wrong")
        self.assertEqual(self.client.post(target + "/submissions", json=changed).status_code, 409)

    def test_two_high_error_tests_require_a_decision_and_choice_is_idempotent(self) -> None:
        path = self.create_path()
        first = self.complete_test(path, unknown=True)
        self.assertFalse(first["suggest_lower_level"])
        second = self.complete_test(path, unknown=True)
        self.assertEqual(second["allowed_levels"], ["easy", "stay"])
        state = self.client.get(self.url(path) + "/state").json()
        self.assertEqual(state["status"], "decision_required")
        self.assertFalse(state["lesson_access"])
        blocked = self.client.post(self.url(path), json={"level": "normal"})
        self.assertEqual(blocked.status_code, 409)
        target = self.url(path) + f"/{second['lesson_id']}/level-choice"
        self.assertEqual(self.client.post(target, json={"level": "normal"}).status_code, 409)
        selected = self.client.post(target, json={"level": "easy"})
        self.assertEqual(selected.status_code, 200, selected.text)
        self.assertEqual(self.client.post(target, json={"level": "easy"}).json(), selected.json())
        self.assertEqual(self.client.post(target, json={"level": "stay"}).status_code, 409)
        next_path = self.client.get("/api/v1/learning-paths/" + selected.json()["path_id"]).json()
        self.assertEqual(next_path["current_level"], "beginner")
        self.assertEqual(len(map_lessons(next_path)), 10)
        self.assertEqual(self.client.get(self.url(next_path) + "/state").json()["level"], "easy")
        self.assertEqual(self.client.get(self.url(path) + "/state").json()["completed_lessons"], 2)

    def test_stay_continues_the_same_path(self) -> None:
        path = self.create_path()
        self.complete_test(path, unknown=True)
        second = self.complete_test(path, unknown=True)
        result = self.client.post(
            self.url(path) + f"/{second['lesson_id']}/level-choice", json={"level": "stay"}
        )
        self.assertEqual(result.json(), {"selected_level": "stay", "path_id": None})
        self.complete_test(path)
        state = self.client.get(self.url(path) + "/state").json()
        self.assertEqual(state["status"], "completed")
        self.assertTrue(state["lesson_access"])

    def test_easy_to_beginner_creates_a_path_without_required_diagnostics(self) -> None:
        path = self.create_path("easy")
        self.complete_test(path, level="easy", unknown=True)
        second = self.complete_test(path, level="easy", unknown=True)
        response = self.client.post(
            self.url(path) + f"/{second['lesson_id']}/level-choice", json={"level": "beginner"}
        )
        self.assertEqual(response.status_code, 200)
        next_id = response.json()["path_id"]
        state = self.client.get(f"/api/v1/learning-paths/{next_id}/diagnostics/state").json()
        self.assertEqual(state["status"], "not_required")
        self.assertTrue(state["lesson_access"])

    def test_stay_after_the_third_test_unlocks_the_course(self) -> None:
        path = self.create_path()
        self.complete_test(path, unknown=True)
        second = self.complete_test(path, unknown=True)
        self.client.post(
            self.url(path) + f"/{second['lesson_id']}/level-choice", json={"level": "stay"}
        )
        third = self.complete_test(path, unknown=True)
        self.assertEqual(third["lesson_number"], 3)
        state = self.client.get(self.url(path) + "/state").json()
        self.assertEqual(state["status"], "decision_required")
        response = self.client.post(
            self.url(path) + f"/{third['lesson_id']}/level-choice", json={"level": "stay"}
        )
        self.assertEqual(response.status_code, 200)
        state = self.client.get(self.url(path) + "/state").json()
        self.assertEqual(state["status"], "completed")
        self.assertTrue(state["lesson_access"])

    def test_invalid_or_incomplete_unknown_answers_do_not_complete_the_test(self) -> None:
        path = self.create_path()
        lesson = self.open_test(path)
        target = self.url(path) + f"/{lesson['id']}"
        self.assertEqual(self.client.post(target + "/complete", json={}).status_code, 409)
        for value in (False, 1, "true"):
            invalid = self.unknown_answers(lesson)
            invalid["answers"][0]["value"] = {"unknown": value}
            response = self.client.post(target + "/submissions", json=invalid)
            self.assertEqual(response.status_code, 422)
        incomplete = self.unknown_answers(lesson)
        incomplete["answers"].pop()
        response = self.client.post(target + "/submissions", json=incomplete)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get(self.url(path) + "/state").json()["completed_lessons"], 0)

    def test_state_and_choices_are_owner_only(self) -> None:
        path = self.create_path()
        self.complete_test(path, unknown=True)
        second = self.complete_test(path, unknown=True)
        with TestClient(self.app) as stranger:
            stranger.post("/api/v1/guest-session")
            self.assertEqual(stranger.get(self.url(path) + "/state").status_code, 404)
            response = stranger.post(
                self.url(path) + f"/{second['lesson_id']}/level-choice", json={"level": "easy"}
            )
            self.assertEqual(response.status_code, 404)

    def test_failed_level_change_does_not_leave_a_partial_course_or_decision(self) -> None:
        path = self.create_path()
        self.complete_test(path, unknown=True)
        second = self.complete_test(path, unknown=True)
        with patch("app.services.learning.save_starter_stage", side_effect=RuntimeError("write")):
            with TestClient(self.app, raise_server_exceptions=False) as failing:
                failing.cookies.update(self.client.cookies)
                result = failing.post(
                    self.url(path) + f"/{second['lesson_id']}/level-choice", json={"level": "easy"}
                )
                self.assertEqual(result.status_code, 500)
        with connect(self.settings.database_path) as connection:
            paths = connection.execute("SELECT count(*) FROM learning_paths").fetchone()[0]
            self.assertEqual(paths, 1)
            self.assertEqual(
                connection.execute("SELECT count(*) FROM diagnostic_choices").fetchone()[0], 0
            )
