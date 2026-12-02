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
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 23)
            names = {row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")}
            self.assertEqual(names, {
                "guest_sessions", "learning_paths", "stages", "lessons", "lesson_blocks",
                "assessment_records", "lesson_progress", "attempts",
                "accounts", "account_sessions", "pending_registrations", "password_resets", "auth_rate_limits",
                "diagnostics", "diagnostic_attempts",
                "external_identities", "mistake_retries", "learning_time_events", "learning_profiles", "favorite_lessons", "review_items", "review_attempts", "answer_events", "ai_rate_events", "study_sessions", "study_segments", "favorite_blocks", "xp_events", "level_history", "learning_goals", "goal_history", "goal_completions", "course_runs", "lesson_lineage", "user_timezones", "learning_activity_events", "submission_request_keys", "adaptive_preferences", "adaptive_preference_history",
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

    def test_both_version_six_schemas_upgrade_without_data_loss(self):
        for variant in ("course_management", "lesson_objectives"):
            with self.subTest(variant=variant):
                path = self.path.with_name(variant + ".sqlite3")
                initialize_database(path)
                with connect(path, write=True) as connection:
                    for name in ("001_learning.sql", "002_accounts.sql", "003_statistics.sql", "004_diagnostics.sql", "005_external_identities.sql", f"006_{variant}.sql"):
                        connection.executescript((MIGRATION_DIR / name).read_text(encoding="utf-8"))
                    connection.execute("PRAGMA user_version=6")
                    connection.execute("INSERT INTO guest_sessions (id, token_hash, expires_at) VALUES (10, 'existing', 1234)")
                    connection.execute("INSERT INTO learning_paths (id, guest_id, title, topic, current_level, learning_goal) VALUES ('path', 10, 'title', 'topic', 'beginner', 'goal')")
                migrate(path)
                with connect(path) as connection:
                    self.assertEqual(connection.execute("SELECT guest_id FROM learning_paths WHERE id='path'").fetchone()[0], 10)
                    self.assertIn('lifecycle', {row[1] for row in connection.execute('PRAGMA table_info(learning_paths)')})
                    self.assertIn('objective', {row[1] for row in connection.execute('PRAGMA table_info(lessons)')})
                    self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 23)
                    self.assertEqual(connection.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_existing_attempts_enter_review_queue_on_upgrade(self):
        initialize_database(self.path)
        migrate(self.path)
        with connect(self.path, write=True) as db:
            db.execute("INSERT INTO guest_sessions (id, token_hash, expires_at) VALUES (10, 'existing', 1234)")
            db.execute("INSERT INTO learning_paths (id, guest_id, title, topic, current_level, learning_goal) VALUES ('p',10,'title','topic','beginner','goal')")
            db.execute("INSERT INTO stages(id,path_id,position,title) VALUES ('s','p',0,'stage')")
            db.execute("INSERT INTO lessons(id,stage_id,position,title) VALUES ('l','s',0,'lesson')")
            db.execute("INSERT INTO lesson_blocks(lesson_id,block_id,position,public_json) VALUES ('l','b',0,'{}')")
            db.execute("INSERT INTO assessment_records(lesson_id,block_id,private_json) VALUES ('l','b','{}')")
            db.execute("INSERT INTO attempts(lesson_id,request_hash,answers_json,result_json) VALUES ('l','hash','{}','{}')")
            db.execute("DROP TABLE adaptive_preference_history")
            db.execute("DROP TABLE adaptive_preferences")
            db.execute("DROP TABLE submission_request_keys")
            db.execute("DROP TABLE learning_activity_events")
            db.execute("DROP TABLE user_timezones")
            db.execute("DROP TABLE lesson_lineage")
            db.execute("DROP TABLE course_runs")
            db.execute("DROP TABLE goal_completions")
            db.execute("DROP TABLE goal_history")
            db.execute("DROP TABLE learning_goals")
            db.execute("DROP TABLE level_history")
            db.execute("DROP TABLE xp_events")
            db.execute("DROP TABLE favorite_blocks")
            db.execute("DROP TRIGGER transfer_study_sessions")
            db.execute("DROP TABLE study_segments")
            db.execute("DROP TABLE study_sessions")
            db.execute("DROP TABLE ai_rate_events")
            db.execute("DROP TABLE answer_events")
            db.execute("DROP TABLE review_attempts")
            db.execute("DROP TABLE review_items")
            db.execute("PRAGMA user_version=12")
        migrate(self.path)
        with connect(self.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM review_items WHERE lesson_id='l' AND block_id='b'").fetchone()[0],1)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(),[])
