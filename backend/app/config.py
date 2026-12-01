import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

BACKEND_DIR = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class MailSettings:
    mode: Literal["disabled", "test", "smtp"] = "disabled"
    host: str = ""
    port: int = 465
    sender: str = ""
    tls: Literal["implicit", "starttls"] = "implicit"
    username: str = ""
    password: str = field(default="", repr=False)

    @classmethod
    def from_env(cls) -> "MailSettings":
        mode = os.environ.get("LEARNING_MAIL_MODE", "disabled")
        if mode not in {"disabled", "test", "smtp"}:
            raise ValueError("LEARNING_MAIL_MODE must be disabled, test or smtp")
        if mode != "smtp":
            return cls(mode=mode)
        tls = os.environ.get("LEARNING_SMTP_TLS", "implicit")
        if tls not in {"implicit", "starttls"}:
            raise ValueError("LEARNING_SMTP_TLS must be implicit or starttls")
        default_port = "465" if tls == "implicit" else "587"
        try:
            port = int(os.environ.get("LEARNING_SMTP_PORT", default_port))
        except ValueError:
            raise ValueError("LEARNING_SMTP_PORT must be a valid TCP port") from None
        host = os.environ.get("LEARNING_SMTP_HOST", "").strip()
        sender = os.environ.get("LEARNING_SMTP_FROM", "").strip()
        username = os.environ.get("LEARNING_SMTP_USERNAME", "")
        password = os.environ.get("LEARNING_SMTP_PASSWORD", "")
        if not host or not sender or not 1 <= port <= 65535 or "\r" in sender or "\n" in sender:
            raise ValueError("SMTP requires LEARNING_SMTP_HOST, LEARNING_SMTP_FROM and a valid port")
        if bool(username) != bool(password):
            raise ValueError("SMTP username and password must be provided together")
        return cls(mode, host, port, sender, tls, username, password)


@dataclass(frozen=True)
class Settings:
    database_path: Path
    frontend_origins: tuple[str, ...] = ()
    secure_cookie: bool = False
    ai_enabled: bool = False
    ai_engine_dir: Path | None = None
    auth_secret: str | None = field(default=None, repr=False)
    mail: MailSettings = field(default_factory=MailSettings)

    def __post_init__(self) -> None:
        if self.auth_secret is not None and len(self.auth_secret.strip().encode("utf-8")) < 32:
            raise ValueError("LEARNING_AUTH_SECRET must be at least 32 bytes")
        if self.mail.mode != "disabled" and self.auth_secret is None:
            raise ValueError("LEARNING_AUTH_SECRET is required when email is enabled")
        if self.mail.mode == "smtp" and not self.secure_cookie:
            raise ValueError("SMTP mode requires LEARNING_SECURE_COOKIE=1")

    @classmethod
    def from_env(cls) -> "Settings":
        value = os.environ.get("LEARNING_DATABASE_PATH", "data/learning.sqlite3").strip()
        if not value:
            raise ValueError("LEARNING_DATABASE_PATH must not be empty")

        path = Path(value).expanduser()
        origins = tuple(
            origin.strip().rstrip("/")
            for origin in os.environ.get("LEARNING_FRONTEND_ORIGINS", "").split(",")
            if origin.strip()
        )
        if "*" in origins:
            raise ValueError("LEARNING_FRONTEND_ORIGINS must list explicit origins")
        secure = os.environ.get("LEARNING_SECURE_COOKIE", "0")
        if secure not in {"0", "1"}:
            raise ValueError("LEARNING_SECURE_COOKIE must be 0 or 1")
        ai_enabled = os.environ.get("LEARNING_AI_ENABLED", "0")
        if ai_enabled not in {"0", "1"}:
            raise ValueError("LEARNING_AI_ENABLED must be 0 or 1")
        engine_dir = os.environ.get("LEARNING_AI_ENGINE_DIR", "").strip()
        return cls(
            database_path=(BACKEND_DIR / path).resolve(), frontend_origins=origins, secure_cookie=secure == "1",
            ai_enabled=ai_enabled == "1",
            ai_engine_dir=(BACKEND_DIR / Path(engine_dir).expanduser()).resolve() if engine_dir else None,
            auth_secret=os.environ.get("LEARNING_AUTH_SECRET") or None,
            mail=MailSettings.from_env(),
        )
