import hmac
from pathlib import Path
from re import fullmatch
from secrets import randbelow, token_urlsafe
from sqlite3 import Connection, Row
from threading import BoundedSemaphore
from time import time

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError

from app.database.connection import connect
from app.database.identity import (
    Credentials, account_session, guest_owner, new_account_session, new_guest, require_account,
    revoke_session, token_digest,
)
from app.models.auth import Account, ChangePassword, Login, Register, ResetPassword, VerifyCode
from app.services.errors import ApiError
from app.services.mail import CodeMailer, MailDeliveryError, Purpose

CODE_TTL = 10 * 60
CODE_ATTEMPTS = 5
CSRF_TTL = 60 * 60
RATE_WINDOW = 15 * 60
CSRF_FORMAT = r"[A-Za-z0-9_-]{32}\.[0-9]{1,12}\.[a-f0-9]{64}"


def normalize_email(email: str) -> str:
    return email.casefold()


def invalid_code() -> ApiError:
    return ApiError(400, "invalid_code", "The email code is invalid or expired.")


def invalid_credentials() -> ApiError:
    return ApiError(401, "invalid_credentials", "The email or password is incorrect.")


def public_account(row: Row) -> Account:
    return Account(email=row["email"], name=row["name"])


def change_password_and_revoke(connection: Connection, account_id: int, password_hash: str) -> None:
    connection.execute("UPDATE accounts SET password_hash = ? WHERE id = ?", (password_hash, account_id))
    connection.execute("DELETE FROM account_sessions WHERE account_id = ?", (account_id,))
    connection.execute("DELETE FROM password_resets WHERE account_id = ?", (account_id,))


class AuthService:
    def __init__(self, path: Path, secret: str, mailer: CodeMailer | None) -> None:
        self.path = path
        self.secret = secret.encode("utf-8")
        self.mailer = mailer
        self.hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, type=Type.ID)
        self._password_slots = BoundedSemaphore(4)
        self._dummy_hash = self.hasher.hash(token_urlsafe(32))

    def _sign(self, *parts: str) -> str:
        return hmac.digest(self.secret, "\0".join(parts).encode("utf-8"), "sha256").hex()

    def _limit(self, operation: str, client_ip: str, subject: str, *, per_ip: int, per_subject: int) -> None:
        blocked = False
        with connect(self.path, write=True) as connection:
            connection.execute("DELETE FROM auth_rate_limits WHERE reset_at <= unixepoch()")
            for kind, value, limit in (("ip", client_ip, per_ip), ("subject", subject, per_subject)):
                bucket = self._sign("limit", operation, kind, value)
                row = connection.execute(
                    """INSERT INTO auth_rate_limits (bucket, attempts, reset_at) VALUES (?, 1, unixepoch() + ?)
                       ON CONFLICT(bucket) DO UPDATE SET attempts = min(attempts + 1, ?) RETURNING attempts""",
                    (bucket, RATE_WINDOW, limit + 1),
                ).fetchone()
                if row["attempts"] > limit:
                    blocked = True
                    break
        if blocked:
            raise ApiError(429, "rate_limited", "Too many requests. Try again later.")

    def _hash_password(self, password: str) -> str:
        if not self._password_slots.acquire(blocking=False):
            raise ApiError(429, "auth_busy", "Too many password operations. Try again later.")
        try:
            return self.hasher.hash(password)
        finally:
            self._password_slots.release()

    def _check_password(self, stored: str, password: str) -> bool:
        if not self._password_slots.acquire(blocking=False):
            raise ApiError(429, "auth_busy", "Too many password operations. Try again later.")
        try:
            return self.hasher.verify(stored, password)
        except VerifyMismatchError:
            return False
        finally:
            self._password_slots.release()

    def _code(self, purpose: Purpose, nonce: str) -> tuple[str, str]:
        code = f"{randbelow(1_000_000):06d}"
        return code, self._sign(purpose, nonce, code)

    def make_csrf(self, account_token: str | None, existing: str | None) -> str:
        if existing is not None and self.valid_csrf(account_token, existing, existing):
            return existing
        nonce = token_urlsafe(24)
        expires = str(int(time()) + CSRF_TTL)
        signature = self._sign("csrf", token_digest(account_token) or "anonymous", nonce, expires)
        return f"{nonce}.{expires}.{signature}"

    def valid_csrf(self, account_token: str | None, cookie: str | None, header: str | None) -> bool:
        if (
            cookie is None or header is None or fullmatch(CSRF_FORMAT, cookie) is None
            or fullmatch(CSRF_FORMAT, header) is None or not hmac.compare_digest(cookie, header)
        ):
            return False
        nonce, expires, signature = cookie.split(".")
        expected = self._sign("csrf", token_digest(account_token) or "anonymous", nonce, expires)
        return int(expires) > int(time()) and hmac.compare_digest(signature, expected)

    def _require_mailer(self) -> CodeMailer:
        if self.mailer is None:
            raise ApiError(503, "email_unavailable", "Email delivery is not configured.")
        return self.mailer

    def register(self, payload: Register, credentials: Credentials, client_ip: str) -> str:
        mailer = self._require_mailer()
        email_key = normalize_email(payload.email)
        with connect(self.path) as connection:
            if account_session(connection, credentials.account) is not None:
                raise ApiError(409, "already_authenticated", "Sign out before registering another account.")
        self._limit("register", client_ip, email_key, per_ip=15, per_subject=3)
        password_hash = self._hash_password(payload.password.get_secret_value())
        token = token_urlsafe(32)
        digest = token_digest(token)
        code, code_hash = self._code("verify_email", digest)

        with connect(self.path, write=True) as connection:
            connection.execute("DELETE FROM pending_registrations WHERE expires_at <= unixepoch()")
            if connection.execute("SELECT 1 FROM accounts WHERE email_key = ?", (email_key,)).fetchone() is not None:
                # The same public response and cookie are used for an existing address.
                return token
            connection.execute(
                """INSERT INTO pending_registrations
                   (token_hash, email, email_key, name, password_hash, guest_id, code_hash, expires_at, attempts_left)
                   VALUES (?, ?, ?, ?, ?, ?, ?, unixepoch() + ?, ?)""",
                (digest, payload.email, email_key, payload.name, password_hash, guest_owner(connection, credentials.guest),
                 code_hash, CODE_TTL, CODE_ATTEMPTS),
            )

        try:
            mailer.send_code(payload.email, "verify_email", code)
        except MailDeliveryError:
            with connect(self.path, write=True) as connection:
                connection.execute("DELETE FROM pending_registrations WHERE token_hash = ?", (digest,))
            raise ApiError(503, "email_delivery_failed", "Email could not be delivered.") from None
        return token

    def verify_email(
        self, payload: VerifyCode, credentials: Credentials, enrollment_token: str | None, client_ip: str,
    ) -> tuple[Account, str, bool]:
        email_key = normalize_email(payload.email)
        self._limit("verify_email", client_ip, email_key, per_ip=30, per_subject=10)
        digest = token_digest(enrollment_token)
        if digest is None:
            raise invalid_code()
        code_hash = self._sign("verify_email", digest, payload.code.get_secret_value())

        result = None
        with connect(self.path, write=True) as connection:
            if account_session(connection, credentials.account) is not None:
                raise ApiError(409, "already_authenticated", "Sign out before confirming another account.")
            pending = connection.execute(
                """SELECT * FROM pending_registrations WHERE token_hash = ? AND email_key = ?
                   AND expires_at > unixepoch() AND attempts_left > 0""", (digest, email_key),
            ).fetchone()
            if pending is not None:
                if not hmac.compare_digest(pending["code_hash"], code_hash):
                    connection.execute(
                        "UPDATE pending_registrations SET attempts_left = attempts_left - 1 WHERE token_hash = ?",
                        (digest,),
                    )
                else:
                    connection.execute("DELETE FROM pending_registrations WHERE token_hash = ?", (digest,))
                    if connection.execute("SELECT 1 FROM accounts WHERE email_key = ?", (email_key,)).fetchone() is None:
                        result = self._activate_account(connection, pending, credentials)
        if result is None:
            raise invalid_code()
        return result

    def _activate_account(
        self, connection: Connection, pending: Row, credentials: Credentials,
    ) -> tuple[Account, str, bool]:
        current_guest = guest_owner(connection, credentials.guest)
        saved_guest = pending["guest_id"]
        owners = []
        for owner in dict.fromkeys((saved_guest, current_guest)):
            if owner is not None and connection.execute(
                "SELECT 1 FROM accounts WHERE owner_id = ?", (owner,),
            ).fetchone() is None:
                owners.append(owner)
        owner_id = owners[0] if owners else new_guest(connection, usable=False)[0]
        for other_owner in owners[1:]:
            connection.execute("UPDATE learning_paths SET guest_id = ? WHERE guest_id = ?", (owner_id, other_owner))
        connection.executemany("UPDATE guest_sessions SET expires_at = 0 WHERE id = ?", [(owner,) for owner in owners])
        account = connection.execute(
            """INSERT INTO accounts (owner_id, email, email_key, name, password_hash) VALUES (?, ?, ?, ?, ?)
               RETURNING id, email, name""",
            (owner_id, pending["email"], pending["email_key"], pending["name"], pending["password_hash"]),
        ).fetchone()
        connection.execute("DELETE FROM pending_registrations WHERE email_key = ?", (pending["email_key"],))
        revoke_session(connection, credentials.account)
        token = new_account_session(connection, account["id"])
        return public_account(account), token, current_guest in owners

    def login(self, payload: Login, current_token: str | None, client_ip: str) -> tuple[Account, str]:
        email = normalize_email(payload.email)
        self._limit("login", client_ip, email, per_ip=30, per_subject=10)
        with connect(self.path) as connection:
            account = connection.execute("SELECT * FROM accounts WHERE email_key = ?", (email,)).fetchone()
        password = payload.password.get_secret_value()
        valid = self._check_password(self._dummy_hash if account is None else account["password_hash"], password)
        if account is None or not valid:
            raise invalid_credentials()
        with connect(self.path, write=True) as connection:
            current = connection.execute("SELECT * FROM accounts WHERE id = ?", (account["id"],)).fetchone()
            if current is None or current["password_hash"] != account["password_hash"]:
                raise invalid_credentials()
            revoke_session(connection, current_token)
            token = new_account_session(connection, current["id"], payload.remember_me)
            return public_account(current), token

    def logout(self, token: str | None) -> None:
        with connect(self.path, write=True) as connection:
            revoke_session(connection, token)

    def profile(self, token: str | None) -> Account:
        with connect(self.path) as connection:
            return public_account(require_account(connection, token))

    def rename(self, token: str | None, name: str) -> Account:
        with connect(self.path, write=True) as connection:
            account = require_account(connection, token)
            connection.execute("UPDATE accounts SET name = ? WHERE id = ?", (name, account["id"]))
            return Account(name=name, email=account["email"])

    def change_password(self, token: str | None, payload: ChangePassword, client_ip: str) -> tuple[str, bool]:
        with connect(self.path) as connection:
            account = require_account(connection, token)
        self._limit("change_password", client_ip, str(account["id"]), per_ip=20, per_subject=8)
        if not self._check_password(account["password_hash"], payload.current_password.get_secret_value()):
            raise invalid_credentials()
        password_hash = self._hash_password(payload.new_password.get_secret_value())
        with connect(self.path, write=True) as connection:
            current = require_account(connection, token)
            if current["password_hash"] != account["password_hash"]:
                raise invalid_credentials()
            change_password_and_revoke(connection, current["id"], password_hash)
            remembered = bool(current["remembered"])
            return new_account_session(connection, current["id"], remembered), remembered

    def forgot_password(self, address: str, client_ip: str) -> None:
        mailer = self._require_mailer()
        email = normalize_email(address)
        self._limit("forgot_password", client_ip, email, per_ip=15, per_subject=3)
        nonce = token_urlsafe(24)
        code, code_hash = self._code("reset_password", nonce)
        with connect(self.path, write=True) as connection:
            account = connection.execute("SELECT id, email FROM accounts WHERE email_key = ?", (email,)).fetchone()
            if account is None:
                return
            previous = connection.execute(
                "SELECT * FROM password_resets WHERE account_id = ? AND expires_at > unixepoch()", (account["id"],),
            ).fetchone()
            connection.execute(
                """INSERT INTO password_resets (account_id, nonce, code_hash, expires_at, attempts_left)
                   VALUES (?, ?, ?, unixepoch() + ?, ?) ON CONFLICT(account_id) DO UPDATE SET
                   nonce = excluded.nonce, code_hash = excluded.code_hash,
                   expires_at = excluded.expires_at, attempts_left = excluded.attempts_left""",
                (account["id"], nonce, code_hash, CODE_TTL, CODE_ATTEMPTS),
            )
        try:
            mailer.send_code(account["email"], "reset_password", code)
        except MailDeliveryError:
            with connect(self.path, write=True) as connection:
                deleted = connection.execute(
                    "DELETE FROM password_resets WHERE account_id = ? AND nonce = ?", (account["id"], nonce),
                )
                if deleted.rowcount and previous is not None:
                    connection.execute(
                        """INSERT INTO password_resets (account_id, nonce, code_hash, expires_at, attempts_left)
                           VALUES (?, ?, ?, ?, ?)""", tuple(previous),
                    )
            raise ApiError(503, "email_delivery_failed", "Email could not be delivered.") from None

    def reset_password(self, payload: ResetPassword, client_ip: str) -> None:
        email = normalize_email(payload.email)
        self._limit("reset_password", client_ip, email, per_ip=30, per_subject=10)
        password_hash = self._hash_password(payload.new_password.get_secret_value())
        changed = False
        with connect(self.path, write=True) as connection:
            challenge = connection.execute(
                """SELECT password_resets.* FROM password_resets JOIN accounts ON accounts.id = account_id
                   WHERE accounts.email_key = ? AND expires_at > unixepoch() AND attempts_left > 0""", (email,),
            ).fetchone()
            if challenge is not None:
                expected = self._sign("reset_password", challenge["nonce"], payload.code.get_secret_value())
                if hmac.compare_digest(challenge["code_hash"], expected):
                    change_password_and_revoke(connection, challenge["account_id"], password_hash)
                    changed = True
                else:
                    connection.execute(
                        "UPDATE password_resets SET attempts_left = attempts_left - 1 WHERE account_id = ?",
                        (challenge["account_id"],),
                    )
        if not changed:
            raise invalid_code()
