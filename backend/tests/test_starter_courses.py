import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import connect
from app.main import create_app


class StarterCourseTests(TestCase):
    def test_all_courses_are_completable_without_ai(self):
        with TemporaryDirectory() as directory:
            database = Path(directory) / "courses.sqlite3"
            with TestClient(create_app(Settings(database))) as client:
                for direction in ("programming", "english", "neural-networks", "exam-preparation"):
                    with self.subTest(direction=direction):
                        created = client.post("/api/v1/learning-paths", json={
                            "direction_id": direction,
                            "current_level": "beginner",
                            "learning_goal": "Освоить основы",
                        })
                        self.assertEqual(created.status_code, 201, created.text)
                        path = created.json()
                        lessons = path["stages"][0]["lessons"]
                        self.assertEqual(len(lessons), 10)
                        self.assertEqual(len({lesson["title"] for lesson in lessons}), 10)
                        base = f"/api/v1/learning-paths/{path['id']}"
                        for index, lesson in enumerate(lessons):
                            opened = client.post(f"{base}/lessons/{lesson['id']}/start")
                            self.assertEqual(opened.status_code, 200, opened.text)
                            public = opened.json()
                            self.assertNotIn("criteria", opened.text)
                            self.assertNotIn("expected", opened.text)
                            self.assertTrue(any(block["type"] == "theory" for block in public["blocks"]))
                            with connect(database) as connection:
                                rows = connection.execute(
                                    "SELECT block_id, private_json FROM assessment_records WHERE lesson_id = ?",
                                    (lesson["id"],),
                                ).fetchall()
                            records = {row["block_id"]: json.loads(row["private_json"]) for row in rows}
                            answers = []
                            for block in public["blocks"]:
                                if block["type"] not in {"multiple_choice", "text_input", "practice"}:
                                    continue
                                record = records[block["id"]]
                                expected = record["criteria"]["expected"]
                                field = "option_id" if block["type"] == "multiple_choice" else "text"
                                answers.append({"block_id": block["id"], "value": {field: expected}})
                            result = client.post(
                                f"/api/v1/lessons/{lesson['id']}/submissions", json={"answers": answers},
                            )
                            self.assertEqual(result.status_code, 200, result.text)
                            self.assertEqual(result.json()["status"], "completed")
                            self.assertEqual(result.json()["progress"]["completed_lessons"], index + 1)
                        self.assertEqual(client.get(base).json()["status"], "completed")

    def test_recognized_custom_topics_use_starter_courses_without_ai(self):
        with TemporaryDirectory() as directory:
            with TestClient(create_app(Settings(Path(directory) / "courses.sqlite3"))) as client:
                for topic in ("Python", "Английский язык", "Разговорный английский"):
                    response = client.post("/api/v1/learning-paths", json={
                        "custom_topic": topic, "current_level": "beginner", "learning_goal": "Учиться",
                    })
                    self.assertEqual(response.status_code, 201, response.text)
                    self.assertEqual(len(response.json()["stages"][0]["lessons"]), 10)

    def test_three_diagnostics_per_course_work_without_ai(self):
        with TemporaryDirectory() as directory:
            database = Path(directory) / "diagnostics.sqlite3"
            with TestClient(create_app(Settings(database))) as client:
                for direction in ("programming", "english", "neural-networks", "exam-preparation"):
                    path = client.post("/api/v1/learning-paths", json={
                        "direction_id": direction, "current_level": "beginner", "learning_goal": "Учиться",
                    }).json()
                    url = f"/api/v1/learning-paths/{path['id']}/diagnostics"
                    prompts = set()
                    for number in range(1, 4):
                        response = client.post(url, json={"level": "normal"})
                        self.assertEqual(response.status_code, 200, response.text)
                        lesson = response.json()
                        self.assertEqual(len(lesson["blocks"]), 7)
                        prompts.update(block["content"]["prompt"] for block in lesson["blocks"])
                        with connect(database) as connection:
                            row = connection.execute(
                                "SELECT assessments_json FROM diagnostics WHERE id = ?", (lesson["id"],),
                            ).fetchone()
                        assessments = json.loads(row["assessments_json"])
                        answers = {"answers": [
                            {"block_id": item["block_id"], "value": {"option_id": item["correct_option_id"]}}
                            for item in assessments
                        ]}
                        result = client.post(f"{url}/{lesson['id']}/submissions", json=answers)
                        self.assertEqual(result.status_code, 200, result.text)
                        self.assertEqual(result.json()["lesson_number"], number)
                        self.assertEqual(result.json()["incorrect_count"], 0)
                    self.assertEqual(len(prompts), 21)
                    self.assertEqual(client.post(url, json={"level": "normal"}).status_code, 409)
