import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from app.database.migrate import MIGRATIONS, migrate


class MigrationCompatibilityTests(TestCase):
    def test_dev_versions_sixteen_to_twenty_two_preserve_rate_events(self):
        for version in range(16, 23):
            with self.subTest(version=version), TemporaryDirectory() as root:
                path = Path(root) / 'dev.db'
                dev_migrations = MIGRATIONS[:version]
                with patch('app.database.migrate.MIGRATIONS', dev_migrations):
                    migrate(path)
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute('INSERT INTO ai_rate_events(occurred_at) VALUES (1234)')
                migrate(path)
                migrate(path)
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(
                        db.execute('PRAGMA user_version').fetchone()[0], len(MIGRATIONS)
                    )
                    self.assertEqual(db.execute(
                        'SELECT occurred_at FROM ai_rate_events'
                    ).fetchone()[0], 1234)
                    self.assertIn('diagnostic_level', {
                        row[1] for row in db.execute('PRAGMA table_info(learning_paths)')
                    })
                    self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_stable_versions_sixteen_to_nineteen_preserve_paths(self):
        for version in range(16, 20):
            with self.subTest(version=version), TemporaryDirectory() as root:
                path = Path(root) / 'stable.db'
                stable_migrations = MIGRATIONS[:15] + MIGRATIONS[22:version + 7]
                with patch('app.database.migrate.MIGRATIONS', stable_migrations):
                    migrate(path)
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute(
                        "INSERT INTO guest_sessions VALUES (10, 'existing', 1234)"
                    )
                    db.execute(
                        "INSERT INTO learning_paths "
                        "(id, guest_id, title, topic, current_level, learning_goal) "
                        "VALUES ('p', 10, 'Python', 'Python', 'beginner', 'Learn')"
                    )
                migrate(path)
                migrate(path)
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(
                        db.execute('PRAGMA user_version').fetchone()[0], len(MIGRATIONS)
                    )
                    self.assertEqual(db.execute(
                        "SELECT guest_id FROM learning_paths WHERE id='p'"
                    ).fetchone()[0], 10)
                    self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_published_version_fifteen_upgrades_preserving_data(self):
        with TemporaryDirectory() as root:
            path = Path(root) / 'published.db'
            with patch('app.database.migrate.MIGRATIONS', MIGRATIONS[:15]):
                migrate(path)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("INSERT INTO guest_sessions (id, token_hash, expires_at) VALUES (10, 'existing', 1234)")
                db.execute("INSERT INTO learning_paths (id, guest_id, title, topic, current_level, learning_goal) VALUES ('p',10,'title','topic','beginner','goal')")
            migrate(path)
            with closing(sqlite3.connect(path)) as db, db:
                self.assertEqual(db.execute("SELECT title FROM learning_paths WHERE id='p'").fetchone()[0], 'title')
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 28)
                self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_incompatible_version_fifteen_does_not_change_data(self):
        with TemporaryDirectory() as root:
            path = Path(root) / 'other.db'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE answer_events (id INTEGER)')
                db.execute('CREATE TABLE retained_data (value TEXT)')
                db.execute("INSERT INTO retained_data VALUES ('preserved')")
                db.execute('PRAGMA user_version = 15')
            with self.assertRaisesRegex(RuntimeError, 'Incompatible database migration history'):
                migrate(path)
            with closing(sqlite3.connect(path)) as db, db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 15)
                self.assertEqual(db.execute('SELECT value FROM retained_data').fetchone()[0], 'preserved')
