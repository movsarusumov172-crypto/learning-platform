from pathlib import Path

from app.database.connection import connect

MIGRATIONS = (
    "001_learning.sql", "002_accounts.sql", "003_statistics.sql", "004_diagnostics.sql",
    "005_external_identities.sql", "006_lesson_objectives.sql", "007_diagnostic_flow.sql",
    "008_exercise_workspaces.sql",
    "009_exercise_selection.sql",
)
MIGRATION_DIR = Path(__file__).with_name("migrations")


def migrate(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path, create=True, write=True) as connection:
        current_version = connection.execute("PRAGMA user_version").fetchone()[0]
        if current_version > len(MIGRATIONS):
            raise RuntimeError("The database schema is newer than this Backend")

        for version in range(current_version + 1, len(MIGRATIONS) + 1):
            migration = MIGRATION_DIR / MIGRATIONS[version - 1]
            connection.executescript(migration.read_text(encoding="utf-8"))
            connection.execute(f"PRAGMA user_version = {version}")
