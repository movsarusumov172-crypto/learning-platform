import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.published_engine import (
    PublishedEngineCourse, find_engine_dir, load_published_module,
)
from reference_snapshot import seed_reference_snapshot
from test_learning_api import CORRECT_ANSWERS, CREATE_PATH


class MentorProvider:
    """Answers mentor questions and records what the model was sent."""

    def __init__(self):
        self.requests = []

    async def generate(self, *, system_prompt, user_data, max_output_tokens):
        data = json.loads(user_data)
        self.requests.append(data)
        if "criteria" in data:
            return '{"is_correct": true}'
        return json.dumps({"answer": f"Ответ на: {data['question']}", "kind": "learning"})


class LearnerStateTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.settings = Settings(Path(root) / "test.db")
        folder = find_engine_dir()
        self.provider = MentorProvider()
        engine = PublishedEngineCourse(
            load_published_module(folder), self.provider,
            folder / "python_first_lesson.blocks.json",
        )
        self.client = self.enterContext(TestClient(create_app(self.settings, engine=engine)))

    def ask(self, question, path_id=None):
        context = {"page": "mentor", "topic": "Python"}
        if path_id is not None:
            context["path_id"] = path_id
        response = self.client.post(
            "/api/v1/mentor/messages", json={"question": question, "context": context},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_mentor_conversation_is_saved_per_course_and_sent_back_to_the_model(self):
        path = self.client.post("/api/v1/learning-paths", json=CREATE_PATH).json()
        self.ask("Что такое переменная?", path["id"])
        self.ask("А почему?", path["id"])
        self.ask("Как пользоваться сайтом?")

        follow_up = self.provider.requests[1]["context"]["previous_messages"]
        self.assertEqual(follow_up, [
            {"role": "learner", "text": "Что такое переменная?"},
            {"role": "mentor", "text": "Ответ на: Что такое переменная?"},
        ])
        self.assertNotIn("previous_messages", self.provider.requests[2]["context"])

        course = self.client.get(f"/api/v1/mentor/messages?path_id={path['id']}").json()
        self.assertEqual([message["text"] for message in course["messages"]], [
            "Что такое переменная?", "Ответ на: Что такое переменная?",
            "А почему?", "Ответ на: А почему?",
        ])
        general = self.client.get("/api/v1/mentor/messages").json()
        self.assertEqual([message["role"] for message in general["messages"]], ["learner", "mentor"])

        with TestClient(self.client.app) as stranger:
            stranger.post("/api/v1/guest-session")
            hidden = stranger.get(f"/api/v1/mentor/messages?path_id={path['id']}")
            self.assertEqual(hidden.status_code, 404)
            self.assertEqual(stranger.get("/api/v1/mentor/messages").json(), {"messages": []})

    def test_history_lists_completed_lessons_with_titles(self):
        path = self.client.post("/api/v1/learning-paths", json=CREATE_PATH).json()
        seed_reference_snapshot(self.settings.database_path, path["id"])
        first = self.client.get(f"/api/v1/learning-paths/{path['id']}").json()
        lesson = first["stages"][0]["lessons"][0]
        self.assertEqual(self.client.get("/api/v1/history").json(), [])

        self.client.post(f"/api/v1/learning-paths/{path['id']}/lessons/{lesson['id']}/start")
        submitted = self.client.post(
            f"/api/v1/lessons/{lesson['id']}/submissions", json={"answers": CORRECT_ANSWERS},
        )
        self.assertEqual(submitted.json()["status"], "completed")

        history = self.client.get("/api/v1/history").json()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["lesson_id"], lesson["id"])
        self.assertEqual(history[0]["lesson_title"], lesson["title"])
        self.assertEqual(history[0]["course_title"], first["title"])
        self.assertEqual(self.client.get("/api/v1/history?limit=0").status_code, 422)

    def test_interface_preferences_are_stored_validated_and_private(self):
        self.client.post("/api/v1/guest-session")
        self.assertEqual(self.client.get("/api/v1/preferences").json(), {
            "display_name": None, "show_mentor": True, "reduce_motion": False,
        })
        saved = self.client.put("/api/v1/preferences", json={
            "display_name": "  Аминат  ", "show_mentor": False, "reduce_motion": True,
        })
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(self.client.get("/api/v1/preferences").json(), {
            "display_name": "Аминат", "show_mentor": False, "reduce_motion": True,
        })
        too_long = self.client.put("/api/v1/preferences", json={"display_name": "я" * 81})
        self.assertEqual(too_long.status_code, 422)

        with TestClient(self.client.app) as stranger:
            stranger.post("/api/v1/guest-session")
            self.assertEqual(stranger.get("/api/v1/preferences").json()["display_name"], None)
