import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from app.database.migrate import MIGRATIONS, migrate


class MigrationCompatibilityTests(TestCase):
    def test_foreign_version_23_is_not_mistaken_for_learning_preferences(self):
        with TemporaryDirectory() as root:
            path = Path(root) / 'foreign.db'
            with patch('app.database.migrate.MIGRATIONS', MIGRATIONS[:22]):
                migrate(path)
            with sqlite3.connect(path) as db:
                db.execute("INSERT INTO guest_sessions (id, token_hash, expires_at) VALUES (10, 'existing', 1234)")
                db.execute('CREATE TABLE diagnostic_choices (id INTEGER PRIMARY KEY)')
                db.execute('PRAGMA user_version = 23')
            with self.assertRaisesRegex(RuntimeError, 'Incompatible database migration history'):
                migrate(path)
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 23)
                self.assertEqual(db.execute('SELECT token_hash FROM guest_sessions WHERE id=10').fetchone()[0], 'existing')
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='adaptive_preferences'").fetchone())

    def test_published_version_fifteen_upgrades_preserving_data(self):
        with TemporaryDirectory() as root:
            path = Path(root) / 'published.db'
            with patch('app.database.migrate.MIGRATIONS', MIGRATIONS[:15]):
                migrate(path)
            with sqlite3.connect(path) as db:
                db.execute("INSERT INTO guest_sessions (id, token_hash, expires_at) VALUES (10, 'existing', 1234)")
                db.execute("INSERT INTO learning_paths (id, guest_id, title, topic, current_level, learning_goal) VALUES ('p',10,'title','topic','beginner','goal')")
            migrate(path)
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute("SELECT title FROM learning_paths WHERE id='p'").fetchone()[0], 'title')
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 23)
                self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_incompatible_version_fifteen_does_not_change_data(self):
        with TemporaryDirectory() as root:
            path = Path(root) / 'other.db'
            with sqlite3.connect(path) as db:
                db.execute('CREATE TABLE answer_events (id INTEGER)')
                db.execute('CREATE TABLE retained_data (value TEXT)')
                db.execute("INSERT INTO retained_data VALUES ('preserved')")
                db.execute('PRAGMA user_version = 15')
            with self.assertRaisesRegex(RuntimeError, 'Incompatible database migration history'):
                migrate(path)
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 15)
                self.assertEqual(db.execute('SELECT value FROM retained_data').fetchone()[0], 'preserved')
