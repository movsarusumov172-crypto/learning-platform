from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from test_learning_api import CREATE_PATH

class LearningTimeTests(TestCase):
 def test_time_is_idempotent_isolated_and_persistent(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    pid=client.post('/api/v1/learning-paths',json=CREATE_PATH).json()['id']; url=f'/api/v1/learning-paths/{pid}/time'
    data={'request_id':'same','seconds':60}
    with ThreadPoolExecutor(max_workers=4) as pool:
     results=list(pool.map(lambda _:client.post(url,json=data),range(4)))
    self.assertTrue(all(r.status_code==200 and r.json()['total_seconds']==60 for r in results))
    self.assertEqual(client.post(url,json={'request_id':'same','seconds':61}).status_code,409)
    self.assertEqual(client.post(url,json={'request_id':'new','seconds':3601}).status_code,422)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.get(url).status_code,404)
   with TestClient(create_app(settings)) as restarted:
    restarted.cookies.update(client.cookies); self.assertEqual(restarted.get(url).json()['total_seconds'],60)
