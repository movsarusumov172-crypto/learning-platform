from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import connect
from app.main import create_app


class KnowledgeMapTests(TestCase):
    def test_preferences_persist_and_are_owner_scoped(self):
        with TemporaryDirectory() as root:
            database = Path(root) / 'learning.sqlite3'
            app = create_app(Settings(database))
            with TestClient(app) as client, TestClient(app) as other:
                path = client.post('/api/v1/learning-paths', json={
                    'direction_id': 'english', 'current_level': 'beginner', 'learning_goal': 'Разговор',
                }).json()['id']
                url = f'/api/v1/learning-paths/{path}/adaptive-preferences'
                payload = {'pace': 'normal', 'minutes_per_day': 40, 'target_date': '2027-01-30'}
                self.assertEqual(client.get(url).json()['preferences'], None)
                for _ in range(2):
                    result = client.put(url, json=payload)
                    self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(result.json()['preferences']['target_date'], '2027-01-30')
                other.post('/api/v1/guest-session')
                self.assertEqual(other.get(url).status_code, 404)
                self.assertEqual(other.put(url, json=payload).status_code, 404)
                with connect(database) as db:
                    self.assertEqual(db.execute('SELECT count(*) FROM adaptive_preference_history').fetchone()[0], 1)
                with TestClient(create_app(Settings(database))) as restarted:
                    restarted.cookies.update(client.cookies)
                    self.assertEqual(restarted.get(url).json()['preferences']['minutes_per_day'], 40)

    def test_no_evidence_is_unknown_and_other_users_are_isolated(self):
        with TemporaryDirectory() as root:
            app = create_app(Settings(Path(root) / 'learning.sqlite3'))
            with TestClient(app) as client, TestClient(app) as other:
                created = client.post('/api/v1/learning-paths', json={
                    'direction_id': 'programming', 'current_level': 'beginner', 'learning_goal': 'Учиться',
                })
                self.assertEqual(created.status_code, 201, created.text)
                path = created.json()['id']
                result = client.get(f'/api/v1/learning-paths/{path}/knowledge-map')
                self.assertEqual(result.status_code, 200)
                self.assertTrue(result.json()['nodes'])
                self.assertTrue(all(node['mastery_percent'] is None and node['status'] == 'not_started' for node in result.json()['nodes']))
                other.post('/api/v1/guest-session')
                self.assertEqual(other.get(f'/api/v1/learning-paths/{path}/knowledge-map').status_code, 404)

    def test_repeated_answers_to_one_block_do_not_create_more_evidence(self):
        with TemporaryDirectory() as root:
            database = Path(root) / 'learning.sqlite3'
            app = create_app(Settings(database))
            with TestClient(app) as client:
                path = client.post('/api/v1/learning-paths', json={
                    'direction_id': 'programming', 'current_level': 'beginner', 'learning_goal': 'Учиться',
                }).json()
                lesson = path['stages'][0]['lessons'][0]['id']
                opened = client.post(f"/api/v1/learning-paths/{path['id']}/lessons/{lesson}/start").json()
                block = next(b['id'] for b in opened['blocks'] if b['type'] == 'multiple_choice')
                with connect(database, write=True) as db:
                    for i in range(10):
                        db.execute("INSERT INTO answer_events(lesson_id,block_id,source,source_id,is_correct,feedback,created_at) VALUES (?,?,'lesson',?,1,'ok',unixepoch())", (lesson, block, i + 1))
                node = client.get(f"/api/v1/learning-paths/{path['id']}/knowledge-map").json()['nodes'][0]
                self.assertEqual(node['attempts'], 10)
                self.assertEqual(node['distinct_exercises'], 1)
                self.assertEqual(node['status'], 'learning')
                self.assertIsNone(node['mastery_percent'])
                self.assertEqual(node['observed_accuracy_percent'], 100)

    def test_one_attempt_with_multiple_answers_is_counted_once(self):
        with TemporaryDirectory() as root:
            database = Path(root) / 'learning.sqlite3'
            app = create_app(Settings(database))
            with TestClient(app) as client:
                path = client.post('/api/v1/learning-paths', json={
                    'direction_id': 'programming', 'current_level': 'beginner', 'learning_goal': 'Учиться',
                }).json()
                lesson = path['stages'][0]['lessons'][0]['id']
                opened = client.post(f"/api/v1/learning-paths/{path['id']}/lessons/{lesson}/start").json()
                blocks = [b['id'] for b in opened['blocks'] if b['type'] in {'multiple_choice', 'text_input', 'practice'}]
                with connect(database, write=True) as db:
                    for block in blocks:
                        db.execute("INSERT INTO answer_events(lesson_id,block_id,source,source_id,is_correct,feedback,created_at) VALUES (?,?,'lesson',1,1,'ok',unixepoch())", (lesson, block))
                node = client.get(f"/api/v1/learning-paths/{path['id']}/knowledge-map").json()['nodes'][0]
                self.assertEqual(node['attempts'], 1)
                self.assertEqual(node['correct_answers'], len(blocks))
                self.assertEqual(node['mastery_percent'], 100)
