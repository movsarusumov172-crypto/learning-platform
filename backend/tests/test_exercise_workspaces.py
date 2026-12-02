from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import connect
from app.main import create_app
from app.services.published_engine import (
    PublishedEngineCourse, find_engine_dir, load_published_module,
)
from test_starter_courses import AssessmentProvider, answers_for, map_lessons


class WorkspaceTests(TestCase):
    def setUp(self) -> None:
        root = Path(self.enterContext(TemporaryDirectory()))
        self.settings = Settings(root / "workspaces.sqlite3")
        source = find_engine_dir()
        module = load_published_module(source)
        self.provider = AssessmentProvider(module.ProviderError)
        engine = PublishedEngineCourse(
            module, self.provider, source / "python_first_lesson.blocks.json",
        )
        self.app = create_app(self.settings, engine=engine)
        self.client = self.enterContext(TestClient(self.app))
        self.path = self.client.post("/api/v1/learning-paths", json={
            "direction_id": "programming", "current_level": "beginner",
            "learning_goal": "Самостоятельно писать код",
        }).json()
        self.lesson = map_lessons(self.path)[0]
        self.base = f"/api/v1/learning-paths/{self.path['id']}/lessons/{self.lesson['id']}"
        self.client.post(self.base + "/start")

    def check(self, source: str, *, block: str = "repair"):
        return self.client.post(self.base + f"/blocks/{block}/submissions", json={
            "value": {"text": source},
        })

    def test_workspace_prefills_the_broken_program_and_is_persisted(self) -> None:
        response = self.client.get(self.base + "/blocks/repair/workspace")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["widget"]["starter_code"], "print('Привет)")
        self.assertIsNone(response.json()["result"])
        self.assertNotIn("rubric", response.text)
        self.assertNotIn("criteria", response.text)
        independent = self.client.get(self.base + "/blocks/independent/workspace").json()
        self.assertEqual(independent["widget"]["starter_code"], "")
        self.assertEqual(self.provider.calls, [])
        with connect(self.settings.database_path) as connection:
            self.assertEqual(connection.execute(
                "SELECT count(*) FROM exercise_workspaces"
            ).fetchone()[0], 2)

    def test_individual_check_restores_feedback_and_full_lesson_reuses_evaluation(self) -> None:
        wrong = self.check("wrong")
        self.assertFalse(wrong.json()["is_correct"])
        correct = self.check("correct")
        self.assertTrue(correct.json()["is_correct"])
        calls = len(self.provider.calls)
        self.assertEqual(self.check("correct").json(), correct.json())
        self.assertEqual(len(self.provider.calls), calls)
        state = self.client.get(self.base + "/blocks/repair/workspace").json()
        self.assertEqual(state["answer"], {"text": "correct"})
        self.assertTrue(state["result"]["is_correct"])
        progress = self.client.get(f"/api/v1/learning-paths/{self.path['id']}/progress").json()
        self.assertEqual(progress["completed_lessons"], 0)
        lesson = self.client.post(self.base + "/start").json()
        final = self.client.post(f"/api/v1/lessons/{self.lesson['id']}/submissions",
                                 json=answers_for(lesson))
        self.assertEqual(final.status_code, 200, final.text)
        self.assertEqual(final.json()["status"], "completed")
        self.assertEqual(len(self.provider.calls), calls + 2)
        self.assertEqual(self.check("changed").status_code, 409)

    def test_invalid_or_foreign_exercises_cannot_be_checked(self) -> None:
        with TestClient(self.app) as stranger:
            stranger.post("/api/v1/guest-session")
            self.assertEqual(stranger.get(self.base + "/blocks/repair/workspace").status_code, 404)
            self.assertEqual(stranger.post(self.base + "/blocks/repair/submissions", json={
                "value": {"text": "correct"},
            }).status_code, 404)
        self.assertEqual(self.check("correct", block="goal").status_code, 422)
        self.assertEqual(self.check("correct", block="explain").status_code, 422)
        self.assertEqual(self.check(" ").status_code, 422)
        self.assertEqual(self.check("x" * 20001).status_code, 422)
        locked = map_lessons(self.path)[1]
        target = self.base.replace(self.lesson["id"], locked["id"])
        self.assertEqual(self.client.get(target + "/blocks/repair/workspace").status_code, 409)

    def test_failed_grading_does_not_save_a_result(self) -> None:
        self.provider.fail = True
        self.assertEqual(self.check("correct").status_code, 503)
        state = self.client.get(self.base + "/blocks/repair/workspace").json()
        self.assertIsNone(state["answer"])
        self.assertIsNone(state["result"])

    def test_rechecking_cached_code_restores_the_last_selected_answer(self) -> None:
        self.assertTrue(self.check("correct").json()["is_correct"])
        self.assertFalse(self.check("wrong").json()["is_correct"])
        self.assertTrue(self.check("correct").json()["is_correct"])
        self.assertEqual(len(self.provider.calls), 2)
        state = self.client.get(self.base + "/blocks/repair/workspace").json()
        self.assertEqual(state["answer"], {"text": "correct"})
        self.assertTrue(state["result"]["is_correct"])

    def test_diagnostic_keeps_individual_errors_after_correction(self) -> None:
        path = self.client.post("/api/v1/learning-paths", json={
            "direction_id": "programming", "current_level": "beginner",
            "diagnostic_level": "normal", "learning_goal": "Проверить навыки",
        }).json()
        base = f"/api/v1/learning-paths/{path['id']}/diagnostics"
        lesson = self.client.post(base, json={"level": "normal"}).json()
        target = base + f"/{lesson['id']}"
        workspace = self.client.get(target + "/blocks/question-1/workspace")
        self.assertEqual(workspace.status_code, 200, workspace.text)
        self.assertEqual(workspace.json()["widget"]["starter_code"], "print('Привет)")
        for source in ("wrong", "correct"):
            response = self.client.post(target + "/blocks/question-1/submissions", json={
                "value": {"text": source},
            })
            self.assertEqual(response.status_code, 200, response.text)
        calls = len(self.provider.calls)
        submitted = self.client.post(target + "/submissions", json=answers_for(lesson))
        self.assertEqual(submitted.status_code, 200, submitted.text)
        self.assertTrue(all(result["is_correct"] for result in submitted.json()["results"]))
        self.assertEqual(submitted.json()["incorrect_count"], 1)
        self.assertEqual(len(self.provider.calls), calls + 6)
        completed = self.client.post(target + "/complete", json={})
        self.assertEqual(completed.json()["incorrect_count"], 1)
        refused = self.client.post(target + "/blocks/question-1/submissions", json={
            "value": {"text": "changed"},
        })
        self.assertEqual(refused.status_code, 409)
