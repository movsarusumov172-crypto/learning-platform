import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    database_path: Path
    frontend_origins: tuple[str, ...] = ()
    secure_cookie: bool = False
    ai_enabled: bool = False
    ai_engine_dir: Path | None = None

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
        )
