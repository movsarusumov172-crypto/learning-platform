from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.database.connection import connect
from test_learning_api import CREATE_PATH, CORRECT_ANSWERS

class MistakesTests(TestCase):
 def test_retry_is_isolated_persistent_and_idempotent(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); lesson=path['stages'][0]['lessons'][0]['id']; pid=path['id']
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start')
    wrong=[{'block_id':'valid-name','value':{'option_id':'a'}},*CORRECT_ANSWERS[1:]]
    self.assertEqual(client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':wrong}).status_code,200)
    self.assertEqual(len(client.get('/api/v1/mistakes').json()),1)
    url=f'/api/v1/lessons/{lesson}/mistakes/valid-name/attempts'
    data={'request_id':'same','value':{'option_id':'b'}}
    with ThreadPoolExecutor(max_workers=4) as pool:
     responses=list(pool.map(lambda _: client.post(url,json=data),range(4)))
    self.assertTrue(all(r.status_code==200 and r.json()['is_correct'] for r in responses))
    self.assertEqual(client.post(url,json={'request_id':'same','value':{'option_id':'a'}}).status_code,409)
    self.assertEqual(client.get('/api/v1/mistakes').json(),[])
    with connect(settings.database_path) as db:
     self.assertEqual(db.execute('SELECT count(*) FROM mistake_retries').fetchone()[0],1)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session')
     self.assertEqual(stranger.post(url,json=data).status_code,404)
   with TestClient(create_app(settings)) as restarted:
    restarted.cookies.update(client.cookies)
    self.assertEqual(restarted.post(url,json=data).status_code,200)
    self.assertEqual(restarted.get('/api/v1/mistakes').json(),[])
