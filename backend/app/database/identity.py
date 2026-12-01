from dataclasses import dataclass
from hashlib import sha256
from re import fullmatch
from secrets import token_urlsafe
from sqlite3 import Connection, Row

from app.services.errors import ApiError

GUEST_TTL = 30 * 24 * 60 * 60
SESSION_TTL = 12 * 60 * 60
REMEMBER_TTL = 30 * 24 * 60 * 60


@dataclass(frozen=True, repr=False)
class Credentials:
    guest: str | None
    account: str | None


def token_digest(token: str | None) -> str | None:
    if token is None or fullmatch(r"[A-Za-z0-9_-]{43}", token) is None:
        return None
    return sha256(token.encode("ascii")).hexdigest()


def guest_owner(connection: Connection, token: str | None) -> int | None:
    digest = token_digest(token)
    if digest is None:
        return None
    row = connection.execute(
        "SELECT id FROM guest_sessions WHERE token_hash = ? AND expires_at > unixepoch()", (digest,),
    ).fetchone()
    return None if row is None else row["id"]


def new_guest(connection: Connection, *, usable: bool = True) -> tuple[int, str]:
    token = token_urlsafe(32)
    row = connection.execute(
        """INSERT INTO guest_sessions (token_hash, expires_at)
           VALUES (?, CASE WHEN ? THEN unixepoch() + ? ELSE 0 END) RETURNING id""",
        (token_digest(token), usable, GUEST_TTL),
    ).fetchone()
    return row["id"], token


def account_session(connection: Connection, token: str | None) -> Row | None:
    digest = token_digest(token)
    if digest is None:
        return None
    return connection.execute(
        """SELECT accounts.*, account_sessions.remembered FROM account_sessions
           JOIN accounts ON accounts.id = account_sessions.account_id
           WHERE account_sessions.token_hash = ? AND account_sessions.expires_at > unixepoch()""",
        (digest,),
    ).fetchone()


def require_account(connection: Connection, token: str | None) -> Row:
    session = account_session(connection, token)
    if session is None:
        raise ApiError(401, "account_session_required", "A valid account session is required.")
    return session


def learning_owner(connection: Connection, credentials: Credentials) -> int | None:
    if credentials.account is not None:
        return require_account(connection, credentials.account)["owner_id"]
    return guest_owner(connection, credentials.guest)


def require_learning_owner(connection: Connection, credentials: Credentials) -> int:
    owner = learning_owner(connection, credentials)
    if owner is None:
        raise ApiError(401, "guest_session_required", "A valid guest session is required.")
    return owner


def revoke_session(connection: Connection, token: str | None) -> None:
    digest = token_digest(token)
    if digest is not None:
        connection.execute("DELETE FROM account_sessions WHERE token_hash = ?", (digest,))


def new_account_session(connection: Connection, account_id: int, remembered: bool = False) -> str:
    token = token_urlsafe(32)
    ttl = REMEMBER_TTL if remembered else SESSION_TTL
    connection.execute("DELETE FROM account_sessions WHERE expires_at <= unixepoch()")
    connection.execute(
        "INSERT INTO account_sessions (token_hash, account_id, expires_at, remembered) VALUES (?, ?, unixepoch() + ?, ?)",
        (token_digest(token), account_id, ttl, remembered),
    )
    return token
