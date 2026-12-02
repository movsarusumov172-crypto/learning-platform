from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from test_learning_api import CREATE_PATH
from reference_snapshot import seed_reference_snapshot

class FavoritesTests(TestCase):
 def test_favorite_is_idempotent_and_isolated(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); lesson=path['stages'][0]['lessons'][0]['id']; url=f'/api/v1/lessons/{lesson}/favorite'
    seed_reference_snapshot(app.state.settings.database_path, path['id'])
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(lambda _:client.put(url),range(4)))
    self.assertTrue(all(r.status_code==204 for r in results)); self.assertEqual(len(client.get('/api/v1/favorites').json()),1)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.put(url).status_code,404)
   with TestClient(create_app(settings)) as restarted:
    restarted.cookies.update(client.cookies); self.assertEqual(len(restarted.get('/api/v1/favorites').json()),1); self.assertEqual(restarted.delete(url).status_code,204); self.assertEqual(restarted.delete(url).status_code,204)

 def test_favorite_exercises_are_filtered_and_private(self):
  with TemporaryDirectory() as root:
   app=create_app(Settings(Path(root)/'test.db'))
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); lesson=path['stages'][0]['lessons'][0]['id']; pid=path['id']
    seed_reference_snapshot(app.state.settings.database_path, path['id'])
    url=f'/api/v1/lessons/{lesson}/blocks/valid-name/favorite'
    self.assertEqual(client.put(url).status_code,204); self.assertEqual(client.put(url).status_code,204)
    results=client.get('/api/v1/favorites/items',params={'type':'exercise','path_id':pid})
    self.assertEqual(len(results.json()),1); self.assertNotIn('expected',results.text)
    self.assertEqual(client.get('/api/v1/favorites/items',params={'type':'lesson'}).json(),[])
    self.assertEqual(client.put(f'/api/v1/lessons/{lesson}/blocks/theory/favorite').status_code,404)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.put(url).status_code,404)
    client.post(f'/api/v1/learning-paths/{pid}/archive'); self.assertEqual(len(client.get('/api/v1/favorites/items').json()),1)
    client.delete(f'/api/v1/learning-paths/{pid}'); self.assertEqual(client.get('/api/v1/favorites/items').json(),[])
