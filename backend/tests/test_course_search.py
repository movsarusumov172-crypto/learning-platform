from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class CourseSearchTests(TestCase):
    def test_search_sort_and_owner_isolation(self):
        with TemporaryDirectory() as directory:
            app = create_app(Settings(Path(directory) / "search.sqlite3"))
            with TestClient(app) as client, TestClient(app) as stranger:
                for direction in ("programming", "english", "neural-networks"):
                    response = client.post("/api/v1/learning-paths", json={
                        "direction_id": direction, "current_level": "beginner", "learning_goal": "Учиться",
                    })
                    self.assertEqual(response.status_code, 201, response.text)
                all_paths = client.get("/api/v1/learning-paths").json()
                ascending = client.get("/api/v1/learning-paths", params={"sort": "title_asc"}).json()
                descending = client.get("/api/v1/learning-paths", params={"sort": "title_desc"}).json()
                self.assertEqual([p["title"].casefold() for p in ascending], sorted(p["title"].casefold() for p in all_paths))
                self.assertEqual([p["title"] for p in descending], list(reversed([p["title"] for p in ascending])))
                term = all_paths[0]["topic"].upper()
                found = client.get("/api/v1/learning-paths", params={"search": f" {term} "}).json()
                self.assertTrue(found)
                self.assertTrue(all(term.casefold() in p["title"].casefold() or term.casefold() in p["topic"].casefold() for p in found))
                stranger.post("/api/v1/guest-session")
                self.assertEqual(stranger.get("/api/v1/learning-paths", params={"search": term}).json(), [])
                self.assertEqual(client.get("/api/v1/learning-paths", params={"sort": "unknown"}).status_code, 422)
