from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from test_learning_api import CREATE_PATH

class ServerTimeTests(TestCase):
 def test_sessions_enforce_server_time_and_inactivity_after_restart(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client, patch('app.services.study_sessions.time.time',return_value=1000) as clock:
    pid=client.post('/api/v1/learning-paths',json=CREATE_PATH).json()['id']; base=f'/api/v1/learning-paths/{pid}'
    self.assertEqual(client.post(base+'/time',json={'request_id':'fake','seconds':3600}).status_code,409)
    result=client.post(base+'/study-sessions',json={'request_id':'start'}); self.assertEqual(result.status_code,200)
    session=result.json()['id']; url=f'/api/v1/study-sessions/{session}'
    self.assertEqual(client.post(base+'/study-sessions',json={'request_id':'different'}).status_code,409)
    self.assertEqual(client.post(base+'/study-sessions',json={'request_id':'start'}).json()['id'],session)
    clock.return_value=1030; self.assertEqual(client.post(url+'/heartbeat').status_code,200)
    self.assertEqual(client.get(base+'/time').json()['total_seconds'],30)
    clock.return_value=1050; self.assertEqual(client.post(url+'/pause').json()['status'],'paused')
    clock.return_value=1100; self.assertEqual(client.post(url+'/resume').json()['status'],'running')
    clock.return_value=1120; client.post(url+'/heartbeat')
    self.assertEqual(client.get(base+'/time').json()['total_seconds'],70)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.post(url+'/finish').status_code,404)
   with TestClient(create_app(settings)) as restarted, patch('app.services.study_sessions.time.time',return_value=1400):
    restarted.cookies.update(client.cookies)
    self.assertEqual(restarted.post(url+'/heartbeat').json()['status'],'finished')
    self.assertEqual(restarted.get(base+'/time').json()['total_seconds'],70)
    self.assertEqual(restarted.get('/api/v1/learning-time/statistics').json()['confirmed_total_seconds'],70)
    self.assertEqual(restarted.post(base+'/study-sessions',json={'request_id':'new'}).status_code,200)
