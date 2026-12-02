from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.database.connection import connect
from test_learning_api import CREATE_PATH, CORRECT_ANSWERS
from reference_snapshot import seed_reference_snapshot

class DashboardTests(TestCase):
 def test_dashboard_uses_real_course_progress_and_time(self):
  with TemporaryDirectory() as root:
   app=create_app(Settings(Path(root)/'test.db'))
   with TestClient(app) as client:
    p=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); pid=p['id']; lesson=p['stages'][0]['lessons'][0]['id']; second=p['stages'][0]['lessons'][1]['id']
    seed_reference_snapshot(Path(root)/'test.db', pid)
    with connect(app.state.settings.database_path,write=True) as db: db.execute("INSERT INTO learning_time_events(path_id,request_id,seconds) VALUES (?, 'legacy', 42)",(pid,))
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start'); client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':CORRECT_ANSWERS})
    d=client.get('/api/v1/dashboard').json()
    self.assertEqual(d['completed_lessons'],1); self.assertEqual(d['gamification']['xp'],50); self.assertEqual(d['learning_seconds'],42); self.assertEqual(d['next_lesson']['lesson_id'],second); self.assertEqual(d['review_mastery']['attempts'],0)
   with TestClient(app) as stranger:
    stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.get('/api/v1/dashboard').json()['learning_seconds'],0)
