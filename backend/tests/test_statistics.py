from contextlib import closing
from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from reference_snapshot import seed_reference_snapshot
from test_learning_api import CREATE_PATH, CORRECT_ANSWERS


class StatisticsTests(TestCase):
    def test_guest_statistics_use_saved_attempts_and_isolate_owners(self) -> None:
        with TemporaryDirectory() as root:
            app = create_app(Settings(Path(root) / "test.db"))
            with TestClient(app) as client:
                path = client.post("/api/v1/learning-paths", json=CREATE_PATH).json()
                path_id = path["id"]
                seed_reference_snapshot(Path(root) / "test.db", path_id)
                lesson = path["stages"][0]["lessons"][0]["id"]
                url = f"/api/v1/learning-paths/{path_id}"
                empty = client.get(url + "/statistics").json()
                self.assertEqual(empty["completion_percent"], 0)
                self.assertIsNone(empty["success_percent"])
                self.assertEqual(empty["errors"], [])
                client.post(f"{url}/lessons/{lesson}/start")
                wrong = [{"block_id": "valid-name", "value": {"option_id": "a"}}, *CORRECT_ANSWERS[1:]]
                submit = f"/api/v1/lessons/{lesson}/submissions"
                client.post(submit, json={"answers": wrong})
                client.post(submit, json={"answers": wrong})
                client.post(submit, json={"answers": CORRECT_ANSWERS})
                stats = client.get(url + "/statistics").json()
                self.assertEqual((stats["correct_answers"], stats["incorrect_answers"]), (5, 1))
                self.assertEqual(stats["success_percent"], 83.33)
                self.assertEqual(stats["completion_percent"], 10)
                self.assertEqual(stats["remaining_lessons"], 9)
                self.assertEqual(stats["activity"][0]["attempts"], 2)
                self.assertEqual(stats["weak_topics"][0]["lesson_id"], lesson)
                self.assertEqual(stats["errors"][0]["block"]["id"], "valid-name")
                self.assertIsInstance(stats["errors"][0]["attempt_id"], str)
                self.assertNotIn("expected", str(stats))
                self.assertEqual(client.get("/api/v1/statistics").json(), stats)
                with closing(TestClient(app)) as stranger:
                    stranger.post("/api/v1/learning-paths", json=CREATE_PATH)
                    self.assertEqual(stranger.get(url + "/statistics").status_code, 404)
                    self.assertEqual(stranger.get("/api/v1/statistics").json()["correct_answers"], 0)
