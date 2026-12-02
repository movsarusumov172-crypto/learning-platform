import time
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from test_learning_api import CREATE_PATH

class DailyGoalTests(TestCase):
 def test_minutes_goal_and_changes_cannot_duplicate_reward(self):
  with TemporaryDirectory() as root:
   app=create_app(Settings(Path(root)/'test.db'))
   with TestClient(app) as client, patch('app.services.study_sessions.time.time',return_value=time.time()) as clock:
    pid=client.post('/api/v1/learning-paths',json=CREATE_PATH).json()['id']
    self.assertEqual(client.put('/api/v1/daily-goals',json={'type':'minutes','target':1}).status_code,200)
    session=client.post(f'/api/v1/learning-paths/{pid}/study-sessions',json={'request_id':'s'}).json()['id']
    clock.return_value+=60
    self.assertEqual(client.post(f'/api/v1/study-sessions/{session}/heartbeat').status_code,200)
    self.assertTrue(client.get('/api/v1/daily-goals').json()['completed'])
    self.assertEqual(client.get('/api/v1/gamification').json()['xp'],25)
    client.put('/api/v1/daily-goals',json={'type':'minutes','target':1})
    self.assertEqual(client.get('/api/v1/gamification').json()['xp'],25)
    self.assertEqual(len(client.get('/api/v1/daily-goals/calendar').json()),1)
    self.assertEqual(len(client.get('/api/v1/daily-goals/history').json()),2)
