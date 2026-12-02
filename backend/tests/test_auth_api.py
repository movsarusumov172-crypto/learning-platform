from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import MailSettings, Settings
from app.database.connection import connect
from app.main import create_app
from reference_snapshot import seed_reference_snapshot
from app.services.mail import MailDeliveryError, TestMailbox

AUTH = "/api/v1/auth"
PATHS = "/api/v1/learning-paths"
EMAIL = "Student@example.com"
PASSWORD = "Development password 42"
NEW_PASSWORD = "New development pass 43"
CREATE_PATH = {"direction_id": "programming", "current_level": "beginner", "learning_goal": "Learn variables"}
CORRECT_ANSWERS = [
    {"block_id": "valid-name", "value": {"option_id": "b"}},
    {"block_id": "example-name", "value": {"text": "score"}},
    {"block_id": "assignment", "value": {"text": "points = 7"}},
]


class AuthApiTests(TestCase):
    def setUp(self) -> None:
        root = self.enterContext(TemporaryDirectory())
        self.settings = Settings(
            Path(root) / "test.db", auth_secret="test-only-auth-hmac-value-for-fixtures", mail=MailSettings(mode="test"),
        )
        self.app = create_app(self.settings)
        self.client = self.enterContext(TestClient(self.app))
        self.mailbox = self.app.state.auth_service.mailer
        self.assertIsInstance(self.mailbox, TestMailbox)

    def csrf(self, client: TestClient) -> str:
        response = client.get(f"{AUTH}/csrf")
        self.assertEqual(response.status_code, 200)
        return response.json()["csrf_token"]

    def send(self, client: TestClient, endpoint: str, body: dict | None = None, *, method: str = "POST"):
        return client.request(method, endpoint, json=body, headers={"X-CSRF-Token": self.csrf(client)})

    def register(self, client: TestClient, email: str = EMAIL):
        return self.send(client, f"{AUTH}/register", {
            "name": "  Student  ", "email": email, "password": PASSWORD, "password_confirmation": PASSWORD,
        })

    def verify_email(self, client: TestClient, code: str, email: str = EMAIL):
        return self.send(client, f"{AUTH}/verify-email", {"email": email, "code": code})

    def sign_up(self, client: TestClient, email: str = EMAIL):
        started = self.register(client, email)
        self.assertEqual(started.status_code, 202, started.text)
        result = self.verify_email(client, self.mailbox.outbox[-1].code, email)
        self.assertEqual(result.status_code, 200, result.text)
        return result

    def login(self, client: TestClient, email: str = EMAIL, password: str = PASSWORD, remember: bool = False):
        return self.send(client, f"{AUTH}/login", {"email": email, "password": password, "remember_me": remember})

    def create_guest_path(self, client: TestClient) -> tuple[str, str]:
        response = client.post(PATHS, json=CREATE_PATH)
        self.assertEqual(response.status_code, 201, response.text)
        data = response.json()
        seed_reference_snapshot(self.settings.database_path, data["id"])
        return data["id"], data["stages"][0]["lessons"][0]["id"]

    def test_guest_registration_preserves_existing_attempts_and_progress_on_another_device(self) -> None:
        path, lesson = self.create_guest_path(self.client)
        original_guest = self.client.cookies.get("learning_guest")
        self.assertEqual(self.client.post(f"{PATHS}/{path}/lessons/{lesson}/start").status_code, 200)
        submitted = self.client.post(f"/api/v1/lessons/{lesson}/submissions", json={"answers": CORRECT_ANSWERS})
        self.assertEqual(submitted.json()["status"], "completed")
        before = self.client.get(f"{PATHS}/{path}/progress").json()

        started = self.register(self.client)
        self.assertEqual(started.status_code, 202)
        self.assertIn("HttpOnly", started.headers["Set-Cookie"])
        self.assertEqual(self.client.get(f"{AUTH}/me").status_code, 401)
        self.assertEqual(self.login(self.client).status_code, 401)
        message = self.mailbox.outbox[-1]
        self.assertEqual(message.purpose, "verify_email")
        self.assertNotIn(message.code, started.text)
        with closing(TestClient(self.app)) as stranger:
            self.assertEqual(self.verify_email(stranger, message.code).status_code, 400)

        confirmed = self.verify_email(self.client, message.code, "STUDENT@example.com")
        self.assertEqual(confirmed.json(), {"name": "Student", "email": EMAIL})
        session_cookie = next(item for item in confirmed.headers.get_list("Set-Cookie") if item.startswith("learning_session="))
        self.assertIn("HttpOnly", session_cookie)
        self.assertNotIn("Max-Age", session_cookie)
        self.assertIsNone(self.client.cookies.get("learning_guest"))
        self.assertEqual(self.client.get(f"{PATHS}/{path}/progress").json(), before)
        account_stats = self.client.get("/api/v1/statistics").json()
        self.assertEqual(account_stats["completed_lessons"], 1)
        self.assertEqual(account_stats["correct_answers"], 3)
        self.assertEqual(self.client.get(f"{AUTH}/me/learning-paths").json()["learning_paths"][0]["id"], path)
        with closing(TestClient(self.app)) as stale_guest:
            stale_guest.cookies.set("learning_guest", original_guest)
            self.assertEqual(stale_guest.get(f"{PATHS}/{path}/progress").status_code, 401)

        with TestClient(create_app(self.settings)) as other_device:
            signed_in = self.login(other_device, "student@EXAMPLE.COM", remember=True)
            self.assertEqual(signed_in.status_code, 200, signed_in.text)
            self.assertIn("Max-Age=2592000", signed_in.headers["Set-Cookie"])
            self.assertEqual(other_device.get(f"{PATHS}/{path}/progress").json(), before)
            self.assertEqual(other_device.get("/api/v1/statistics").json(), account_stats)
            path_list = other_device.get(f"{AUTH}/me/learning-paths").json()["learning_paths"]
            self.assertEqual(len(path_list), 1)
            self.assertEqual(path_list[0]["stages"][0]["lessons"][0]["status"], "completed")

        with connect(self.settings.database_path) as connection:
            account = connection.execute("SELECT owner_id, password_hash FROM accounts").fetchone()
            self.assertTrue(account["password_hash"].startswith("$argon2id$"))
            self.assertEqual(connection.execute("SELECT guest_id FROM learning_paths").fetchone()[0], account["owner_id"])
            self.assertEqual(connection.execute("SELECT count(*) FROM attempts").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT count(*) FROM pending_registrations").fetchone()[0], 0)

    def test_existing_account_does_not_absorb_guest_paths_and_logout_revokes_only_this_session(self) -> None:
        self.sign_up(self.client)
        account_path = self.send(self.client, PATHS, CREATE_PATH).json()["id"]
        with closing(TestClient(self.app)) as visitor:
            guest_path, _ = self.create_guest_path(visitor)
            self.assertEqual(self.login(visitor).status_code, 200)
            old_account_cookie = visitor.cookies.get("learning_session")
            ids = [path["id"] for path in visitor.get(f"{AUTH}/me/learning-paths").json()["learning_paths"]]
            self.assertEqual(ids, [account_path])
            self.assertEqual(visitor.get(f"{PATHS}/{guest_path}").status_code, 404)
            self.assertEqual(self.send(visitor, f"{AUTH}/logout").status_code, 204)
            self.assertEqual(visitor.get(f"{PATHS}/{guest_path}").status_code, 200)
            self.assertEqual(visitor.get(f"{PATHS}/{account_path}").status_code, 404)
        with closing(TestClient(self.app)) as replay:
            replay.cookies.set("learning_session", old_account_cookie)
            self.assertEqual(replay.get(f"{AUTH}/me").status_code, 401)
            self.assertEqual(replay.get(f"{PATHS}/{account_path}").status_code, 401)
        self.assertEqual(self.client.get(f"{AUTH}/me").status_code, 200)

    def test_email_uniqueness_and_code_validation_are_not_disclosed(self) -> None:
        mismatched = self.send(self.client, f"{AUTH}/register", {
            "name": "Student", "email": EMAIL, "password": PASSWORD, "password_confirmation": NEW_PASSWORD,
        })
        self.assertEqual(mismatched.status_code, 422)
        self.assertNotIn(PASSWORD, mismatched.text)
        self.assertEqual(len(self.mailbox.outbox), 0)

        self.sign_up(self.client)
        code = self.mailbox.outbox[-1].code
        with closing(TestClient(self.app)) as stranger:
            duplicate = self.register(stranger, "sTudEnT@example.com")
            self.assertEqual(duplicate.status_code, 202)
            self.assertEqual(duplicate.json(), {"status": "accepted"})
            self.assertEqual(len(self.mailbox.outbox), 1)
            self.assertEqual(self.verify_email(stranger, code).status_code, 400)
        with connect(self.settings.database_path) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM accounts").fetchone()[0], 1)

    def test_verification_code_expires_and_locks_after_five_wrong_attempts(self) -> None:
        self.assertEqual(self.register(self.client).status_code, 202)
        code = self.mailbox.outbox[-1].code
        wrong = f"{(int(code) + 1) % 1000000:06d}"
        for _ in range(5):
            self.assertEqual(self.verify_email(self.client, wrong).status_code, 400)
        self.assertEqual(self.verify_email(self.client, code).status_code, 400)
        with connect(self.settings.database_path) as connection:
            stored = connection.execute("SELECT code_hash, attempts_left FROM pending_registrations").fetchone()
            self.assertEqual(stored["attempts_left"], 0)
            self.assertNotEqual(stored["code_hash"], code)
        self.assertEqual(self.register(self.client).status_code, 202)
        with connect(self.settings.database_path, write=True) as connection:
            connection.execute("UPDATE pending_registrations SET expires_at = 0")
        self.assertEqual(self.verify_email(self.client, self.mailbox.outbox[-1].code).status_code, 400)

    def test_password_reset_revokes_all_sessions_and_consumes_email_code(self) -> None:
        self.sign_up(self.client)
        with closing(TestClient(self.app)) as other_device:
            self.assertEqual(self.login(other_device, remember=True).status_code, 200)
            unknown = self.send(other_device, f"{AUTH}/password/forgot", {"email": "unknown@example.com"})
            self.assertEqual(unknown.json(), {"status": "accepted"})
            self.assertEqual(len(self.mailbox.outbox), 1)
            known = self.send(other_device, f"{AUTH}/password/forgot", {"email": "STUDENT@example.com"})
            self.assertEqual(known.json(), unknown.json())
            reset = self.mailbox.outbox[-1]
            self.assertEqual(reset.purpose, "reset_password")
            self.assertEqual(reset.recipient, EMAIL)
            payload = {
                "email": EMAIL, "code": reset.code, "new_password": NEW_PASSWORD, "password_confirmation": NEW_PASSWORD,
            }
            response = self.send(other_device, f"{AUTH}/password/reset", payload)
            self.assertEqual(response.status_code, 204, response.text)
            self.assertEqual(other_device.get(f"{AUTH}/me").status_code, 401)
            self.assertEqual(self.client.get(f"{AUTH}/me").status_code, 401)
            self.assertEqual(self.send(other_device, f"{AUTH}/password/reset", payload).status_code, 400)
            self.assertEqual(self.login(other_device).status_code, 401)
            self.assertEqual(self.login(other_device, password=NEW_PASSWORD).status_code, 200)

    def test_password_reset_code_expires_and_is_locked_after_wrong_guesses(self) -> None:
        self.sign_up(self.client)
        self.assertEqual(self.send(self.client, f"{AUTH}/password/forgot", {"email": EMAIL}).status_code, 202)
        code = self.mailbox.outbox[-1].code
        payload = {"email": EMAIL, "new_password": NEW_PASSWORD, "password_confirmation": NEW_PASSWORD}
        wrong = f"{(int(code) + 1) % 1000000:06d}"
        for _ in range(5):
            self.assertEqual(self.send(self.client, f"{AUTH}/password/reset", {**payload, "code": wrong}).status_code, 400)
        self.assertEqual(self.send(self.client, f"{AUTH}/password/reset", {**payload, "code": code}).status_code, 400)

        self.assertEqual(self.send(self.client, f"{AUTH}/password/forgot", {"email": EMAIL}).status_code, 202)
        with connect(self.settings.database_path, write=True) as connection:
            connection.execute("UPDATE password_resets SET expires_at = 0")
        fresh = self.mailbox.outbox[-1].code
        self.assertEqual(self.send(self.client, f"{AUTH}/password/reset", {**payload, "code": fresh}).status_code, 400)
        self.assertEqual(self.client.get(f"{AUTH}/me").status_code, 200)

    def test_profile_change_password_and_cross_account_access(self) -> None:
        self.sign_up(self.client)
        renamed = self.send(self.client, f"{AUTH}/me", {"name": "New name"}, method="PATCH")
        self.assertEqual(renamed.json()["name"], "New name")
        account_path = self.send(self.client, PATHS, CREATE_PATH).json()["id"]
        with closing(TestClient(self.app)) as another:
            self.sign_up(another, "other@example.com")
            self.assertEqual(another.get(f"{PATHS}/{account_path}/progress").status_code, 404)
            self.assertEqual(another.get(f"{AUTH}/me/learning-paths").json(), {"learning_paths": []})
        with closing(TestClient(self.app)) as another_session:
            self.assertEqual(self.login(another_session).status_code, 200)
            first_token = self.client.cookies.get("learning_session")
            change = self.send(self.client, f"{AUTH}/password/change", {
                "current_password": PASSWORD, "new_password": NEW_PASSWORD, "password_confirmation": NEW_PASSWORD,
            })
            self.assertEqual(change.status_code, 204, change.text)
            self.assertNotEqual(self.client.cookies.get("learning_session"), first_token)
            self.assertEqual(another_session.get(f"{AUTH}/me").status_code, 401)
            self.assertEqual(self.login(another_session, password=NEW_PASSWORD).status_code, 200)

    def test_csrf_requires_a_matching_signed_token_and_fresh_session_binding(self) -> None:
        body = {"email": EMAIL, "password": PASSWORD}
        self.assertEqual(self.client.post(f"{AUTH}/login", json=body).status_code, 403)
        anonymous_token = self.csrf(self.client)
        self.assertEqual(self.client.post(f"{AUTH}/login", json=body, headers={
            "Origin": "https://untrusted.invalid", "X-CSRF-Token": anonymous_token,
        }).status_code, 403)
        nonce, expiry, _ = anonymous_token.split(".")
        forgery = f"{nonce}.{expiry}.{'0' * 64}"
        with closing(TestClient(self.app)) as malicious:
            malicious.cookies.set("learning_csrf", forgery)
            self.assertEqual(malicious.post(f"{AUTH}/login", json=body, headers={"X-CSRF-Token": forgery}).status_code, 403)
        self.sign_up(self.client)
        self.assertEqual(self.client.post(PATHS, json=CREATE_PATH, headers={"X-CSRF-Token": anonymous_token}).status_code, 403)
        self.assertEqual(self.client.post(PATHS, json=CREATE_PATH).status_code, 403)
        self.assertEqual(self.send(self.client, PATHS, CREATE_PATH).status_code, 201)

    def test_login_throttle_blocks_correct_password_after_ten_failures(self) -> None:
        self.sign_up(self.client)
        with closing(TestClient(self.app)) as other:
            for _ in range(10):
                self.assertEqual(self.login(other, password="incorrect").status_code, 401)
            response = self.login(other, email="STUDENT@example.com")
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.json()["error"]["code"], "rate_limited")

    def test_mail_failure_is_reported_without_registering_or_exposing_data(self) -> None:
        with patch.object(self.mailbox, "send_code", side_effect=MailDeliveryError("private SMTP server reply")):
            response = self.register(self.client)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "email_delivery_failed")
        self.assertNotIn("private SMTP server reply", response.text)
        self.assertIsNone(self.client.cookies.get("learning_enrollment"))
        with connect(self.settings.database_path) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM pending_registrations").fetchone()[0], 0)

    def test_mail_without_smtp_configuration_does_not_claim_to_send(self) -> None:
        settings = Settings(self.settings.database_path, auth_secret=self.settings.auth_secret)
        with TestClient(create_app(settings)) as disabled:
            unavailable = self.register(disabled)
            self.assertEqual(unavailable.status_code, 503)
            self.assertEqual(unavailable.json()["error"]["code"], "email_unavailable")
            self.create_guest_path(disabled)

    def test_secure_configuration_uses_host_only_cookies_and_allows_csrf_header(self) -> None:
        origin = "https://frontend.example.test"
        settings = Settings(
            self.settings.database_path, (origin,), secure_cookie=True,
            auth_secret=self.settings.auth_secret, mail=MailSettings(mode="test"),
        )
        with TestClient(create_app(settings), base_url="https://api.example.test") as secure:
            preflight = secure.options(f"{AUTH}/me", headers={
                "Origin": origin, "Access-Control-Request-Method": "PATCH", "Access-Control-Request-Headers": "X-CSRF-Token",
            })
            self.assertEqual(preflight.headers["access-control-allow-credentials"], "true")
            created = secure.get(f"{AUTH}/csrf")
            header = created.headers["Set-Cookie"]
            for attribute in ("__Host-learning_csrf=", "Path=/", "Secure", "HttpOnly", "SameSite=lax"):
                self.assertIn(attribute, header)
            self.assertNotIn("Domain=", header)
