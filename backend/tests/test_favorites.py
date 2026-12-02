from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from test_learning_api import CREATE_PATH

class FavoritesTests(TestCase):
 def test_favorite_is_idempotent_and_isolated(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); lesson=path['stages'][0]['lessons'][0]['id']; url=f'/api/v1/lessons/{lesson}/favorite'
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(lambda _:client.put(url),range(4)))
    self.assertTrue(all(r.status_code==204 for r in results)); self.assertEqual(len(client.get('/api/v1/favorites').json()),1)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.put(url).status_code,404)
   with TestClient(create_app(settings)) as restarted:
    restarted.cookies.update(client.cookies); self.assertEqual(len(restarted.get('/api/v1/favorites').json()),1); self.assertEqual(restarted.delete(url).status_code,204); self.assertEqual(restarted.delete(url).status_code,204)
