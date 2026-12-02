import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.database.connection import connect, initialize_database
from app.database.migrate import MIGRATION_DIR, migrate


class MigrationTests(TestCase):
    def setUp(self) -> None:
        root = self.enterContext(TemporaryDirectory())
        self.path = Path(root) / "data" / "learning.sqlite3"

    def test_upgrade_an_empty_database_and_repeat(self) -> None:
        initialize_database(self.path)
        migrate(self.path)
        migrate(self.path)
        with connect(self.path) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 8)
            names = {row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")}
            self.assertEqual(names, {
                "guest_sessions", "learning_paths", "stages", "lessons", "lesson_blocks",
                "assessment_records", "lesson_progress", "attempts",
                "accounts", "account_sessions", "pending_registrations", "password_resets", "auth_rate_limits",
                "diagnostics", "diagnostic_attempts", "diagnostic_choices",
                "external_identities",
                "exercise_workspaces", "exercise_attempts",
            })

    def test_account_migration_preserves_existing_guest_ownership(self) -> None:
        initialize_database(self.path)
        with connect(self.path, write=True) as connection:
            connection.executescript((MIGRATION_DIR / "001_learning.sql").read_text(encoding="utf-8"))
            connection.execute("PRAGMA user_version = 1")
            connection.execute("INSERT INTO guest_sessions (id, token_hash, expires_at) VALUES (10, 'existing', 1234)")
            connection.execute("""
                INSERT INTO learning_paths (id, guest_id, title, topic, current_level, learning_goal)
                VALUES ('path', 10, 'Python', 'Python', 'beginner', 'Learn')
            """)
        migrate(self.path)
        with connect(self.path) as connection:
            row = connection.execute("SELECT guest_id FROM learning_paths WHERE id = 'path'").fetchone()
            self.assertEqual(row["guest_id"], 10)
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_migration_rolls_back_whole_schema_when_a_statement_fails(self) -> None:
        initialize_database(self.path)
        with connect(self.path, write=True) as connection:
            connection.execute("CREATE TABLE stages (id TEXT PRIMARY KEY)")
        with self.assertRaises(sqlite3.OperationalError):
            migrate(self.path)
        with connect(self.path) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 0)
            names = {row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")}
            self.assertEqual(names, {"stages"})
