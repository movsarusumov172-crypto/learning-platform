from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.database.connection import connect
from test_learning_api import CREATE_PATH

class LearningTimeTests(TestCase):
 def test_legacy_time_is_preserved_and_client_reports_are_rejected(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    pid=client.post('/api/v1/learning-paths',json=CREATE_PATH).json()['id']; url=f'/api/v1/learning-paths/{pid}/time'
    with connect(settings.database_path,write=True) as db: db.execute("INSERT INTO learning_time_events(path_id,request_id,seconds) VALUES (?, 'old', 60)",(pid,))
    self.assertEqual(client.post(url,json={'request_id':'new','seconds':3600}).status_code,409)
    self.assertEqual(client.get(url).json()['total_seconds'],60)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.get(url).status_code,404)
   with TestClient(create_app(settings)) as restarted:
    restarted.cookies.update(client.cookies); self.assertEqual(restarted.get(url).json()['total_seconds'],60)
