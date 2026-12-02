from pathlib import Path
from sqlite3 import Connection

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
    "016_ai_rate_limit.sql",
    "017_study_sessions.sql",
    "018_favorite_blocks.sql",
    "019_xp_events.sql",
    "020_daily_goals.sql",
    "021_course_runs.sql",
    "022_activity_timezones.sql",
    # Catalog and course-generation migrations follow the ones production applied first.
    "023_diagnostic_flow.sql", "024_exercise_workspaces.sql", "025_exercise_selection.sql",
    "026_course_generation.sql",
    "027_mentor_messages.sql", "028_interface_preferences.sql",
)
MIGRATION_DIR = Path(__file__).with_name("migrations")


def _columns(connection: Connection, table: str) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM pragma_table_info(?)", (table,))}


def _already_applied(connection: Connection, filename: str) -> bool:
    # Catalog versions 7–9 existed before Backend's versions 6–15 reached dev.
    # Retain saved diagnostics, editor code and attempts when joining these histories.
    if filename == "007_generated_course.sql":
        return "objective" in _columns(connection, "lessons")
    if filename == "023_diagnostic_flow.sql":
        has_level = "diagnostic_level" in _columns(connection, "learning_paths")
        if has_level:
            if ("completion_json" not in _columns(connection, "diagnostics") or
                    not _columns(connection, "diagnostic_choices")):
                raise RuntimeError("The existing diagnostic schema is incomplete")
        return has_level
    if filename == "024_exercise_workspaces.sql":
        has_workspace = bool(_columns(connection, "exercise_workspaces"))
        has_attempts = bool(_columns(connection, "exercise_attempts"))
        if has_workspace != has_attempts:
            raise RuntimeError("The existing exercise workspace schema is incomplete")
        return has_workspace
    if filename == "025_exercise_selection.sql":
        return "selected_order" in _columns(connection, "exercise_attempts")
    if filename == "026_course_generation.sql":
        return "generation_status" in _columns(connection, "learning_paths")
    if filename == "027_mentor_messages.sql":
        return bool(_columns(connection, "mentor_messages"))
    if filename == "028_interface_preferences.sql":
        return bool(_columns(connection, "interface_preferences"))
    return False


def migrate(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path, create=True, write=True) as connection:
        current_version = connection.execute("PRAGMA user_version").fetchone()[0]
        if current_version > len(MIGRATIONS):
            raise RuntimeError("The database schema is newer than this Backend")
        path_columns = _columns(connection, "learning_paths")
        legacy_catalog = (
            7 <= current_version <= 9 and "diagnostic_level" in path_columns and
            "lifecycle" not in path_columns
        )
        if legacy_catalog:
            current_version = 5

        # Earlier stable builds used 16-19 for the catalog before dev's Backend migrations.
        # Replay the shared prefix, retaining the catalog tables through _already_applied.
        legacy_stable = (
            16 <= current_version <= 19
            and "diagnostic_level" in path_columns
            and not _columns(connection, "ai_rate_events")
        )
        if legacy_stable:
            current_version = 15

        if current_version >= 15:
            columns = {row[1] for row in connection.execute("PRAGMA table_info(answer_events)")}
            if "answer_json" not in columns:
                raise RuntimeError(
                    "Incompatible database migration history; preserve the database "
                    "and reconcile its schema before upgrading"
                )

        for version in range(current_version + 1, len(MIGRATIONS) + 1):
            filename = MIGRATIONS[version - 1]
            if filename == "008_reconcile_course_schema.sql":
                if "lifecycle" not in _columns(connection, "learning_paths"):
                    connection.executescript(
                        (MIGRATION_DIR / "006_course_management.sql").read_text(encoding="utf-8")
                    )
            if not _already_applied(connection, filename):
                connection.executescript((MIGRATION_DIR / filename).read_text(encoding="utf-8"))
            connection.execute(f"PRAGMA user_version = {version}")
