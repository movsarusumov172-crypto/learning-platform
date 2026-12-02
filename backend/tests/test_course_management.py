from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from test_learning_api import CREATE_PATH


class CourseManagementTests(TestCase):
    def test_guest_archive_restore_and_delete_are_persistent_and_isolated(self):
        with TemporaryDirectory() as root:
            settings = Settings(Path(root) / "test.db")
            app = create_app(settings)
            with TestClient(app) as client:
                path = client.post("/api/v1/learning-paths", json=CREATE_PATH).json()["id"]
                url = f"/api/v1/learning-paths/{path}"
                self.assertEqual(len(client.get("/api/v1/learning-paths").json()), 1)
                with closing(TestClient(app)) as stranger:
                    stranger.post("/api/v1/learning-paths", json=CREATE_PATH)
                    self.assertEqual(stranger.post(url + "/archive").status_code, 404)
                    self.assertEqual(stranger.delete(url).status_code, 404)
                self.assertEqual(client.post(url + "/archive").status_code, 204)
                with ThreadPoolExecutor(max_workers=4) as pool:
                    responses = list(pool.map(lambda _: client.post(url + "/archive"), range(4)))
                self.assertTrue(all(response.status_code == 204 for response in responses))
                self.assertEqual(client.get("/api/v1/learning-paths").json(), [])
                self.assertEqual(len(client.get("/api/v1/learning-paths?lifecycle=archived").json()), 1)
                self.assertEqual(client.get("/api/v1/statistics").json()["total_lessons"], 10)
                with TestClient(create_app(settings)) as restarted:
                    restarted.cookies.update(client.cookies)
                    self.assertEqual(len(restarted.get("/api/v1/learning-paths?lifecycle=archived").json()), 1)
                    self.assertEqual(restarted.post(url + "/restore").status_code, 204)
                    self.assertEqual(restarted.delete(url).status_code, 204)
                    self.assertEqual(restarted.delete(url).status_code, 204)
                    self.assertEqual(restarted.get(url).status_code, 404)
                    self.assertEqual(restarted.get("/api/v1/statistics").json()["total_lessons"], 0)
                    self.assertEqual(restarted.post(url + "/restore").status_code, 404)
