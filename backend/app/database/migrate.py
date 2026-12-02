from pathlib import Path

from app.database.connection import connect

MIGRATIONS = (
    "001_learning.sql", "002_accounts.sql", "003_statistics.sql", "004_diagnostics.sql",
    "005_external_identities.sql",
    "006_course_management.sql",
    "007_generated_course.sql",
    "008_reconcile_course_schema.sql",
    "009_mistake_retries.sql",
    "010_learning_time.sql",
    "011_learning_profiles.sql",
    "012_favorites.sql",
    "013_review.sql",
    "014_answer_events.sql",
    "015_mistake_history.sql",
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
            if version == 7:
                columns = {row[1] for row in connection.execute("PRAGMA table_info(lessons)")}
                if "objective" not in columns:
                    connection.executescript(migration.read_text(encoding="utf-8"))
            elif version == 8:
                columns = {row[1] for row in connection.execute("PRAGMA table_info(learning_paths)")}
                if "lifecycle" not in columns:
                    connection.executescript((MIGRATION_DIR / "006_course_management.sql").read_text(encoding="utf-8"))
                connection.executescript(migration.read_text(encoding="utf-8"))
            else:
                connection.executescript(migration.read_text(encoding="utf-8"))
            connection.execute(f"PRAGMA user_version = {version}")
