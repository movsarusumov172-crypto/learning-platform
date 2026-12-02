import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import connect
from app.main import create_app
from app.services.published_engine import PublishedEngineCourse, find_engine_dir, load_published_module


class Provider:
    def __init__(self, error):
        self.error = error
        self.calls = []
        self.failure = None

    async def generate(self, *, system_prompt, user_data, max_output_tokens):
        data = json.loads(user_data)
        self.calls.append(data)
        if self.failure == len(self.calls):
            raise self.error("private provider information")
        if self.failure == "invalid" or (self.failure == "invalid_lesson" and len(self.calls) == 2):
            return '{"invalid": true}'
        if "lesson_objective" in data:
            return json.dumps({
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
                    {"block_id": "text", "evaluation_mode": "semantic", "criteria": {"rubric": "Secret rubric"}},
                    {"block_id": "practice", "evaluation_mode": "semantic", "criteria": {"rubric": "Secret rubric"}},
                ],
            })
        if "topic" in data:
            return json.dumps({"title": "Course", "stages": [{"title": "Stage", "lessons": [
                {"title": "First", "objective": "First objective"},
                {"title": "Second", "objective": "Second objective"},
            ]}]})
        return '{"is_correct": true}'


class GeneratedCourseTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.settings = Settings(Path(root) / "test.sqlite3")
        engine_dir = find_engine_dir()
        module = load_published_module(engine_dir)
        self.provider = Provider(module.ProviderError)
        engine = PublishedEngineCourse(module, self.provider, engine_dir / "python_first_lesson.blocks.json")
        self.client = self.enterContext(TestClient(create_app(self.settings, engine=engine)))

    def create(self, topic):
        return self.client.post("/api/v1/learning-paths", json={
            "custom_topic": topic, "current_level": "intermediate", "learning_goal": "My goal",
        })

    def test_topics_grading_and_next_lesson(self):
        for topic in ("Продвинутый Python", "История музыки", "Астрономия"):
            with self.subTest(topic=topic):
                before = len(self.provider.calls)
                response = self.create(topic)
                self.assertEqual(response.status_code, 201, response.text)
                path = response.json()
                first, second = path["stages"][0]["lessons"]
                self.assertEqual(self.provider.calls[before], {
                    "topic": topic, "goal": "My goal", "level": "intermediate",
                })
                self.assertEqual(self.provider.calls[before + 1]["lesson_objective"], "First objective")
                base = f"/api/v1/learning-paths/{path['id']}"
                lesson = self.client.post(f"{base}/lessons/{first['id']}/start")
                self.assertEqual(lesson.status_code, 200)
                self.assertNotIn("criteria", lesson.text)
                self.assertNotIn("Secret rubric", lesson.text)
                self.assertNotIn("expected", lesson.text)
                answers = {"answers": [
                    {"block_id": "choice", "value": {"option_id": "a"}},
                    {"block_id": "text", "value": {"text": "Answer"}},
                    {"block_id": "practice", "value": {"text": "Answer"}},
                ]}
                result = self.client.post(f"/api/v1/lessons/{first['id']}/submissions", json=answers)
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(result.json()["progress"], {"completed_lessons": 1, "total_lessons": 2})
                next_lesson = self.client.post(f"{base}/lessons/{second['id']}/start")
                self.assertEqual(next_lesson.status_code, 200, next_lesson.text)
                self.assertEqual(self.provider.calls[-1]["lesson_objective"], "Second objective")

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
                self.assertEqual(sum(len(stage["lessons"]) for stage in result.json()["stages"]), 10)
                self.assertEqual(len(self.provider.calls), before)

    def test_unknown_specialization_is_rejected(self):
        response = self.client.post("/api/v1/learning-paths", json={
            "direction_id": "english", "specialization_id": "missing",
            "current_level": "beginner", "learning_goal": "Learn",
        })
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.provider.calls, [])

    def test_storage_failure_rolls_back_generated_course(self):
        with connect(self.settings.database_path, write=True) as connection:
            connection.execute(
                "CREATE TRIGGER reject_assessment BEFORE INSERT ON assessment_records "
                "BEGIN SELECT RAISE(ABORT, 'rejected'); END"
            )
        with TestClient(create_app(self.settings, engine=self.client.app.state.learning_service.engine),
                        raise_server_exceptions=False) as client:
            response = client.post("/api/v1/learning-paths", json={
                "custom_topic": "Astronomy", "current_level": "beginner", "learning_goal": "Learn",
            })
        self.assertEqual(response.status_code, 500)
        with connect(self.settings.database_path) as connection:
            for table in ("learning_paths", "stages", "lessons", "lesson_blocks", "guest_sessions"):
                self.assertEqual(connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)

    def test_failures_do_not_save_anything(self):
        for failure in (1, 2, "invalid", "invalid_lesson"):
            with self.subTest(failure=failure):
                self.provider.calls.clear()
                self.provider.failure = failure
                response = self.create("Astronomy")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {"error": {
                    "code": "generation_unavailable",
                    "message": "Course generation is temporarily unavailable.", "details": {},
                }})
                with connect(self.settings.database_path) as connection:
                    for table in ("learning_paths", "stages", "lessons", "assessment_records", "guest_sessions"):
                        self.assertEqual(connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
