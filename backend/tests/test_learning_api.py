from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import connect
from app.main import create_app
from reference_snapshot import seed_reference_snapshot

PREFIX = "/api/v1"
CREATE_PATH = {
    "direction_id": "programming", "specialization_id": "python", "custom_topic": None,
    "current_level": "beginner", "learning_goal": "Learn variables",
}
CORRECT_ANSWERS = [
    {"block_id": "valid-name", "value": {"option_id": "b"}},
    {"block_id": "example-name", "value": {"text": "score"}},
    {"block_id": "assignment", "value": {"text": "points = 7"}},
]


class LearningApiTests(TestCase):
    def setUp(self) -> None:
        root = self.enterContext(TemporaryDirectory())
        self.settings = Settings(Path(root) / "data" / "learning.sqlite3")
        self.client = self.enterContext(TestClient(create_app(self.settings)))

    def create_path(self, client: TestClient):
        response = client.post(f"{PREFIX}/learning-paths", json=CREATE_PATH)
        self.assertEqual(response.status_code, 201, response.text)
        path = response.json()
        seed_reference_snapshot(self.settings.database_path, path["id"])
        first, second = path["stages"][0]["lessons"][:2]
        return path["id"], first["id"], second["id"], response

    def test_catalog_topic_works_when_generation_disabled(self) -> None:
        response = self.client.post(f"{PREFIX}/learning-paths", json={
            "direction_id": "english", "current_level": "beginner", "learning_goal": "Учиться",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(sum(len(stage["lessons"]) for stage in response.json()["stages"]), 10)

    def test_reference_course_from_guest_to_completed_after_restart(self) -> None:
        directions = self.client.get(f"{PREFIX}/directions").json()["directions"]
        self.assertEqual(directions[0]["id"], CREATE_PATH["direction_id"])
        path_id, first, second, created = self.create_path(self.client)
        path_url = f"{PREFIX}/learning-paths/{path_id}"
        first_start = f"{path_url}/lessons/{first}/start"
        second_start = f"{path_url}/lessons/{second}/start"
        first_submission = f"{PREFIX}/lessons/{first}/submissions"
        cookie_header = created.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie_header)
        self.assertIn("SameSite=lax", cookie_header)
        self.assertEqual(created.headers["Cache-Control"], "no-store")
        self.assertEqual(self.client.post(second_start).status_code, 409)
        self.assertEqual(self.client.post(first_submission, json={"answers": CORRECT_ANSWERS}).status_code, 409)

        opened = self.client.post(first_start)
        self.assertEqual(opened.status_code, 200)
        lesson = opened.json()
        self.assertEqual(set(lesson), {"id", "path_id", "title", "status", "contract_version", "blocks"})
        self.assertEqual(lesson["contract_version"], "1.0")
        self.assertEqual([block["type"] for block in lesson["blocks"]], [
            "theory", "code", "multiple_choice", "text_input", "practice",
        ])
        self.assertNotIn("expected", opened.text)
        self.assertEqual(self.client.post(first_start).json(), lesson)
        self.assertEqual(self.client.post(first_submission, json={"answers": []}).status_code, 422)

        incorrect = [{"block_id": "valid-name", "value": {"option_id": "a"}}, *CORRECT_ANSWERS[1:]]
        failed = self.client.post(first_submission, json={"answers": incorrect})
        self.assertEqual(failed.status_code, 200)
        self.assertEqual(failed.json()["status"], "submitted")
        self.assertEqual(failed.json()["score"], {"value": 2, "maximum": 3})
        self.assertTrue(failed.json()["results"][0]["hint"])
        self.assertEqual(self.client.post(second_start).status_code, 409)

        passed = self.client.post(first_submission, json={"answers": CORRECT_ANSWERS})
        self.assertEqual(passed.status_code, 200)
        self.assertEqual(passed.json()["status"], "completed")
        self.assertEqual(passed.json()["progress"], {"completed_lessons": 1, "total_lessons": 10})
        replay = self.client.post(first_submission, json={"answers": list(reversed(CORRECT_ANSWERS))})
        self.assertEqual(replay.json(), passed.json())
        self.assertEqual(self.client.post(first_start).status_code, 409)

        with TestClient(create_app(self.settings)) as restarted:
            restarted.cookies.update(self.client.cookies)
            path = restarted.get(path_url).json()
            states = [
                lesson["status"] for stage in path["stages"] for lesson in stage["lessons"]
            ]
            self.assertEqual(states, [
                "completed", "available", *(["locked"] * 8),
            ])
            self.assertEqual(restarted.get(f"{path_url}/progress").json(), passed.json()["progress"])
            self.assertEqual(restarted.post(first_submission, json={"answers": CORRECT_ANSWERS}).json(), passed.json())
            self.assertEqual(restarted.post(second_start).status_code, 200)
            final = restarted.post(f"{PREFIX}/lessons/{second}/submissions", json={"answers": [
                {"block_id": "output-value", "value": {"text": "5"}},
            ]})
            self.assertEqual(final.json()["progress"], {"completed_lessons": 2, "total_lessons": 10})
            self.assertEqual(restarted.get(path_url).json()["status"], "active")

        with connect(self.settings.database_path) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM attempts").fetchone()[0], 3)
            self.assertEqual(connection.execute("SELECT count(*) FROM guest_sessions").fetchone()[0], 1)
            cookie = self.client.cookies.get("learning_guest")
            self.assertNotEqual(connection.execute("SELECT token_hash FROM guest_sessions").fetchone()[0], cookie)

    def test_guests_cannot_read_or_change_each_others_paths(self) -> None:
        path_id, first, _, _ = self.create_path(self.client)
        path_url = f"{PREFIX}/learning-paths/{path_id}"
        start_url = f"{path_url}/lessons/{first}/start"
        self.assertEqual(self.client.post(start_url).status_code, 200)

        with TestClient(create_app(self.settings)) as stranger:
            self.assertEqual(stranger.get(f"{path_url}/progress").status_code, 401)
            stranger_path, _, _, _ = self.create_path(stranger)
            self.assertNotEqual(stranger_path, path_id)
            self.assertEqual(stranger.get(path_url).status_code, 404)
            self.assertEqual(stranger.get(f"{path_url}/progress").status_code, 404)
            self.assertEqual(stranger.post(start_url).status_code, 404)
            submission = stranger.post(f"{PREFIX}/lessons/{first}/submissions", json={"answers": CORRECT_ANSWERS})
            self.assertEqual(submission.status_code, 404)

        self.assertEqual(self.client.get(f"{path_url}/progress").json()["completed_lessons"], 0)
        with connect(self.settings.database_path, write=True) as connection:
            connection.execute("UPDATE guest_sessions SET expires_at = 0")
        self.assertEqual(self.client.get(path_url).status_code, 401)

    def test_competing_submissions_only_complete_the_lesson_once(self) -> None:
        path_id, first, _, _ = self.create_path(self.client)
        path_url = f"{PREFIX}/learning-paths/{path_id}"
        self.assertEqual(self.client.post(f"{path_url}/lessons/{first}/start").status_code, 200)
        submit_url = f"{PREFIX}/lessons/{first}/submissions"
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(
                lambda _: self.client.post(submit_url, json={"answers": CORRECT_ANSWERS}), range(8),
            ))
        self.assertTrue(all(response.status_code == 200 for response in responses))
        self.assertTrue(all(response.json() == responses[0].json() for response in responses))

        different = [*CORRECT_ANSWERS[:2], {"block_id": "assignment", "value": {"text": "points=7"}}]
        self.assertEqual(self.client.post(submit_url, json={"answers": different}).status_code, 409)
        with connect(self.settings.database_path) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM attempts").fetchone()[0], 1)

    def test_failed_attempt_write_rolls_back_completion_and_unlock(self) -> None:
        path_id, first, second, _ = self.create_path(self.client)
        path_url = f"{PREFIX}/learning-paths/{path_id}"
        self.assertEqual(self.client.post(f"{path_url}/lessons/{first}/start").status_code, 200)
        with connect(self.settings.database_path, write=True) as connection:
            connection.execute("""
                CREATE TRIGGER reject_test_attempt BEFORE INSERT ON attempts
                BEGIN
                    SELECT RAISE(ABORT, 'test write failure');
                END;
            """)
        url = f"{PREFIX}/lessons/{first}/submissions"
        with TestClient(create_app(self.settings), raise_server_exceptions=False) as failing_client:
            failing_client.cookies.update(self.client.cookies)
            failed = failing_client.post(url, json={"answers": CORRECT_ANSWERS})
            self.assertEqual(failed.status_code, 500)
            self.assertEqual(failed.json()["error"]["code"], "internal_error")
            self.assertNotIn("test write failure", failed.text)

        self.assertEqual(self.client.get(f"{path_url}/progress").json()["completed_lessons"], 0)
        self.assertEqual(self.client.post(f"{path_url}/lessons/{second}/start").status_code, 409)
        with connect(self.settings.database_path, write=True) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM attempts").fetchone()[0], 0)
            connection.execute("DROP TRIGGER reject_test_attempt")
        self.assertEqual(self.client.post(url, json={"answers": CORRECT_ANSWERS}).json()["status"], "completed")

    def test_transport_returns_safe_errors_and_rejects_foreign_post_origin(self) -> None:
        url = f"{PREFIX}/learning-paths"
        refused = self.client.post(url, json=CREATE_PATH, headers={"Origin": "http://untrusted.invalid"})
        self.assertEqual(refused.status_code, 403)
        malformed = self.client.post(url, json={**CREATE_PATH, "unknown": "do-not-echo"})
        self.assertEqual(malformed.status_code, 422)
        self.assertEqual(set(malformed.json()["error"]), {"code", "message", "details"})
        self.assertNotIn("do-not-echo", malformed.text)

        custom = {**CREATE_PATH, "direction_id": None, "specialization_id": None, "custom_topic": "History"}
        self.assertEqual(self.client.post(url, json=custom).status_code, 503)
        self.assertEqual(self.client.post(url, json={**custom, "custom_topic": "Python"}).status_code, 201)

    def test_configured_frontend_origin_and_secure_cookie(self) -> None:
        origin = "https://frontend.example.test"
        settings = Settings(self.settings.database_path, (origin,), secure_cookie=True)
        with TestClient(create_app(settings), base_url="https://api.example.test") as client:
            response = client.options(f"{PREFIX}/learning-paths", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
            })
            self.assertEqual(response.headers["access-control-allow-origin"], origin)
            self.assertEqual(response.headers["access-control-allow-credentials"], "true")
            created = client.post(f"{PREFIX}/learning-paths", json=CREATE_PATH, headers={"Origin": origin})
            self.assertEqual(created.status_code, 201)
            self.assertIn("Secure", created.headers["Set-Cookie"])

    def test_openapi_exposes_contract_routes_and_optional_fields_are_not_nullable(self) -> None:
        schema = self.client.get("/openapi.json").json()
        learning_paths = {path for path in schema["paths"] if not path.startswith("/api/v1/auth/")}
        self.assertEqual(learning_paths, {
            "/api/v1/statistics", "/api/v1/learning-paths/{path_id}/statistics",
            "/api/v1/dashboard",
            "/api/v1/reviews/due", "/api/v1/reviews/history", "/api/v1/lessons/{lesson_id}/reviews/{block_id}/attempts",
            "/api/v1/favorites/items", "/api/v1/lessons/{lesson_id}/blocks/{block_id}/favorite",
            "/api/v1/favorites", "/api/v1/lessons/{lesson_id}/favorite",
            "/api/v1/daily-goals", "/api/v1/daily-goals/history", "/api/v1/daily-goals/calendar",
            "/api/v1/learning-paths/{path_id}/restart", "/api/v1/learning-paths/{path_id}/runs", "/api/v1/learning-paths/{path_id}/next-lesson",
            "/api/v1/xp/history", "/api/v1/levels/history",
            "/api/v1/learning-paths/{path_id}/study-sessions", "/api/v1/study-sessions/{session_id}/{action}", "/api/v1/learning-time/statistics",
            "/api/v1/learning-paths/{path_id}/time", "/api/v1/gamification", "/api/v1/daily-goal",
            "/api/v1/mistakes", "/api/v1/mistakes/summary", "/api/v1/mistakes/training", "/api/v1/lessons/{lesson_id}/mistakes/{block_id}/history", "/api/v1/lessons/{lesson_id}/mistakes/{block_id}/attempts",
            "/api/v1/guest-session",
            "/api/v1/history", "/api/v1/preferences",
            "/api/v1/mentor/messages", "/api/v1/learning-paths/{path_id}/diagnostics",
            "/api/v1/learning-paths/{path_id}/diagnostics/{lesson_id}/submissions",
            "/api/v1/learning-paths/{path_id}/diagnostics/state",
            "/api/v1/learning-paths/{path_id}/diagnostics/{lesson_id}/complete",
            "/api/v1/learning-paths/{path_id}/diagnostics/{lesson_id}/level-choice",
            "/api/v1/learning-paths/{path_id}/archive", "/api/v1/learning-paths/{path_id}/restore",
            "/api/v1/directions", "/api/v1/learning-paths", "/api/v1/learning-paths/{path_id}",
            "/api/v1/learning-paths/{path_id}/progress", "/api/v1/learning-paths/{path_id}/lessons/{lesson_id}/start",
            "/api/v1/lessons/{lesson_id}/submissions",
            "/api/v1/learning-paths/{path_id}/lessons/{lesson_id}/blocks/{block_id}/workspace",
            "/api/v1/learning-paths/{path_id}/lessons/{lesson_id}/blocks/{block_id}/submissions",
            "/api/v1/learning-paths/{path_id}/diagnostics/{lesson_id}/blocks/{block_id}/workspace",
            "/api/v1/learning-paths/{path_id}/diagnostics/{lesson_id}/blocks/{block_id}/submissions",
        })
        errors = schema["paths"]["/api/v1/learning-paths"]["post"]["responses"]
        self.assertIn("ErrorEnvelope", str(errors["default"]))
        self.assertNotIn("HTTPValidationError", str(errors))
        text_input = schema["components"]["schemas"]["TextInputContent"]
        self.assertNotIn("placeholder", text_input["required"])
        self.assertEqual(text_input["properties"]["placeholder"]["type"], "string")
