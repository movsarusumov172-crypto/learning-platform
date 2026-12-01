import json
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import connect
from app.main import create_app
from app.database.connection import connect
from app.services.published_engine import PublishedEngineCourse, find_engine_dir, load_published_module


class Provider:
    def __init__(self):
        self.fail = False
        self.prompts = []

    async def generate(self, *, system_prompt, user_data, max_output_tokens):
        self.prompts.append(system_prompt)
        if self.fail:
            raise ValueError("provider failed")
        data = json.loads(user_data)
        if "lesson_number" not in data:
            return json.dumps({"answer": "Переменная хранит значение.", "kind": "learning"})
        blocks = []
        assessments = []
        for index in range(7):
            key = f"b{index}"
            blocks.append({"id": key, "type": "multiple_choice", "content": {
                "prompt": f"Вопрос {data['lesson_number']} / {index}",
                "options": [{"id": "a", "text": "Да"}, {"id": "b", "text": "Нет"}],
            }})
            assessments.append({"block_id": key, "criteria": "criterion", "correct_option_id": "a"})
        return json.dumps({"blocks": blocks, "assessments": assessments})


class MentorDiagnosticTests(TestCase):
    def test_invalid_diagnostic_generation_does_not_store_a_lesson(self):
        with TemporaryDirectory() as root:
            directory = find_engine_dir()
            module = load_published_module(directory)
            engine = PublishedEngineCourse(module, Provider(), directory / "python_first_lesson.blocks.json")
            settings = Settings(Path(root) / "test.db")
            with TestClient(create_app(settings, engine=engine)) as client:
                path = client.post("/api/v1/learning-paths", json={
                    "direction_id": "programming", "current_level": "beginner", "learning_goal": "Learn Python",
                }).json()
                target = f"/api/v1/learning-paths/{path['id']}/diagnostics"
                with patch("app.services.diagnostic_flow.starter_diagnostic", return_value=None), patch.object(engine.provider, "generate", return_value='{"blocks":[]}'):
                    response = client.post(target, json={"level": "normal"})
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["error"]["code"], "diagnostic_unavailable")
                self.assertNotIn("criteria", response.text)
                with connect(settings.database_path) as connection:
                    self.assertEqual(connection.execute("SELECT count(*) FROM diagnostics").fetchone()[0], 0)
                    self.assertEqual(connection.execute("SELECT count(*) FROM diagnostic_attempts").fetchone()[0], 0)

    def test_guest_can_use_mentor_before_creating_a_course(self):
        with TemporaryDirectory() as root:
            directory = find_engine_dir()
            module = load_published_module(directory)
            engine = PublishedEngineCourse(module, Provider(), directory / "python_first_lesson.blocks.json")
            with TestClient(create_app(Settings(Path(root) / "test.db"), engine=engine)) as client:
                session = client.post("/api/v1/guest-session")
                self.assertEqual(session.json(), {"status": "ready"})
                cookie = client.cookies.get("learning_guest")
                self.assertTrue(cookie)
                self.assertNotIn("Set-Cookie", client.post("/api/v1/guest-session").headers)
                response = client.post("/api/v1/mentor/messages", json={
                    "question": "Как начать?", "context": {"page": "/", "topic": "Python"},
                })
                self.assertEqual(response.status_code, 200)
                self.assertIn("без регистрации", engine.provider.prompts[-1])
                self.assertIn("преподаватель его не назначает", engine.provider.prompts[-1])
                self.assertIn("нет подтверждённой информации", engine.provider.prompts[-1])
                self.assertEqual(client.cookies.get("learning_guest"), cookie)

    def test_guest_context_diagnostics_retry_and_isolation(self):
        with TemporaryDirectory() as root:
            directory = find_engine_dir()
            module = load_published_module(directory)
            provider = Provider()
            engine = PublishedEngineCourse(module, provider, directory / "python_first_lesson.blocks.json")
            app = create_app(Settings(Path(root) / "test.db"), engine=engine)
            with TestClient(app) as client:
                path = client.post("/api/v1/learning-paths", json={
                    "direction_id": "programming", "current_level": "beginner", "learning_goal": "Learn Python",
                }).json()
                path_id = path["id"]
                base = f"/api/v1/learning-paths/{path_id}/diagnostics"
                question = {"question": "Что такое переменная?", "context": {"page": "/", "topic": "Python", "path_id": path_id}}
                mentor = client.post("/api/v1/mentor/messages", json=question)
                self.assertEqual(mentor.json()["kind"], "learning")
                with closing(TestClient(app)) as stranger:
                    stranger.post("/api/v1/learning-paths", json={
                        "direction_id": "programming", "current_level": "beginner", "learning_goal": "Learn",
                    })
                    self.assertEqual(stranger.post("/api/v1/mentor/messages", json=question).status_code, 404)
                    self.assertEqual(stranger.post(base, json={"level": "normal"}).status_code, 404)
                provider.fail = True
                self.assertEqual(client.post(base, json={"level": "normal"}).status_code, 200)
                provider.fail = False
                for number in (1, 2):
                    lesson = client.post(base, json={"level": "normal"}).json()
                    self.assertEqual(len(lesson["blocks"]), 7)
                    self.assertEqual(client.post(base, json={"level": "normal"}).json(), lesson)
                    self.assertNotIn("correct_option_id", str(lesson))
                    with connect(Path(root) / "test.db") as connection:
                        row = connection.execute(
                            "SELECT assessments_json FROM diagnostics WHERE id = ?", (lesson["id"],)
                        ).fetchone()
                    assessments = json.loads(row["assessments_json"])
                    answers = {"answers": []}
                    for index, record in enumerate(assessments):
                        options = lesson["blocks"][index]["content"]["options"]
                        expected = record["correct_option_id"]
                        selected = next(option["id"] for option in options if option["id"] != expected)
                        answers["answers"].append({
                            "block_id": record["block_id"],
                            "value": {"option_id": selected if index < 4 else expected},
                        })
                    target = f"{base}/{lesson['id']}/submissions"
                    result = client.post(target, json=answers)
                    self.assertEqual(result.status_code, 200, result.text)
                    self.assertEqual(result.json()["incorrect_count"], 4)
                    self.assertEqual(result.json()["suggest_lower_level"], number == 2)
                    self.assertEqual(client.post(target, json=answers).json(), result.json())
