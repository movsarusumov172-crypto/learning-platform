import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.database.connection import connect, initialize_database
from app.database.migrate import migrate


class MigrationTests(TestCase):
    def setUp(self) -> None:
        root = self.enterContext(TemporaryDirectory())
        self.path = Path(root) / "data" / "learning.sqlite3"

    def test_upgrade_an_empty_database_and_repeat(self) -> None:
        initialize_database(self.path)
        migrate(self.path)
        migrate(self.path)
        with connect(self.path) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)
            names = {row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")}
            self.assertEqual(names, {
                "guest_sessions", "learning_paths", "stages", "lessons", "lesson_blocks",
                "assessment_records", "lesson_progress", "attempts",
            })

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
