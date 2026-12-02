from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.database.connection import connect
from test_learning_api import CREATE_PATH, CORRECT_ANSWERS
from reference_snapshot import seed_reference_snapshot

class ReviewTests(TestCase):
 def test_schedule_history_and_idempotence(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); pid=path['id']; lesson=path['stages'][0]['lessons'][0]['id']
    seed_reference_snapshot(settings.database_path, pid)
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start'); client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':CORRECT_ANSWERS})
    self.assertEqual(client.get('/api/v1/reviews/due').json(),[])
    with connect(settings.database_path,write=True) as db: db.execute('UPDATE review_items SET due_at=unixepoch()-1')
    self.assertEqual(len(client.get('/api/v1/reviews/due').json()),3)
    url=f'/api/v1/lessons/{lesson}/reviews/valid-name/attempts'; data={'request_id':'same','value':{'option_id':'b'}}
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(lambda _:client.post(url,json=data),range(4)))
    self.assertTrue(all(r.status_code==200 and r.json()['stage']==1 for r in results))
    self.assertEqual(len(client.get('/api/v1/reviews/history').json()),1)
    wrong=client.post(url,json={'request_id':'other','value':{'option_id':'a'}}); self.assertEqual(wrong.json()['stage'],0)
    self.assertEqual(client.post(url,json={'request_id':'same','value':{'option_id':'a'}}).status_code,409)
    self.assertEqual(len(client.get('/api/v1/reviews/history',params={'limit':1,'offset':1}).json()),1)
    self.assertEqual(client.get('/api/v1/reviews/history',params={'limit':0}).status_code,422)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.post(url,json=data).status_code,404)
   with TestClient(create_app(settings)) as restarted:
    restarted.cookies.update(client.cookies); self.assertEqual(len(restarted.get('/api/v1/reviews/history').json()),2)

 def test_configured_intervals_and_saturation(self):
  with TemporaryDirectory() as root, patch.dict('os.environ', {'LEARNING_REVIEW_INTERVALS_DAYS':'2,4,8'}):
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); pid=path['id']; lesson=path['stages'][0]['lessons'][0]['id']
    seed_reference_snapshot(settings.database_path, pid)
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start'); client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':CORRECT_ANSWERS})
    url=f'/api/v1/lessons/{lesson}/reviews/valid-name/attempts'
    for i,stage,days in ((0,1,4),(1,2,8),(2,2,8)):
     result=client.post(url,json={'request_id':str(i),'value':{'option_id':'b'}}).json()
     self.assertEqual(result['stage'],stage); self.assertEqual(result['due_at']-result['reviewed_at'],days*86400)
    result=client.post(url,json={'request_id':'wrong','value':{'option_id':'a'}}).json()
    self.assertEqual(result['stage'],0); self.assertEqual(result['due_at']-result['reviewed_at'],2*86400)
