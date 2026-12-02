from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from test_learning_api import CREATE_PATH, CORRECT_ANSWERS
from reference_snapshot import seed_reference_snapshot

class CourseRestartTests(TestCase):
 def test_restart_archives_history_and_prevents_repeated_xp(self):
  with TemporaryDirectory() as root:
   app=create_app(Settings(Path(root)/'test.db'))
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); pid=path['id']; lesson=path['stages'][0]['lessons'][0]['id']
    seed_reference_snapshot(app.state.settings.database_path, path['id'])
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start'); client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':CORRECT_ANSWERS})
    self.assertEqual(client.get('/api/v1/gamification').json()['xp'],50)
    url=f'/api/v1/learning-paths/{pid}/restart'; payload={'confirm':True,'request_id':'same'}
    self.assertEqual(client.post(url,json={'confirm':False,'request_id':'no'}).status_code,422)
    with ThreadPoolExecutor(max_workers=3) as pool: responses=list(pool.map(lambda _:client.post(url,json=payload),range(3)))
    self.assertTrue(all(r.status_code==200 for r in responses)); new=responses[0].json(); self.assertTrue(all(r.json()['id']==new['id'] for r in responses))
    self.assertEqual(len(client.get(f"/api/v1/learning-paths/{new['id']}/runs").json()),2)
    self.assertEqual(len(client.get('/api/v1/learning-paths?lifecycle=archived').json()),1)
    first=new['stages'][0]['lessons'][0]['id']
    self.assertEqual(client.get(f"/api/v1/learning-paths/{new['id']}/next-lesson").json()['id'],first)
    client.post(f"/api/v1/learning-paths/{new['id']}/lessons/{first}/start")
    self.assertEqual(client.post(f'/api/v1/lessons/{first}/submissions',json={'answers':CORRECT_ANSWERS}).status_code,200)
    self.assertEqual(client.get('/api/v1/gamification').json()['xp'],50)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.post(url,json=payload).status_code,404)
