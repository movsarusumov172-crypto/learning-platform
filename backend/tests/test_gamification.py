from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from test_learning_api import CREATE_PATH, CORRECT_ANSWERS
from reference_snapshot import seed_reference_snapshot

class GamificationTests(TestCase):
 def test_rewards_are_derived_from_unique_completed_lessons(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); pid=path['id']; lesson=path['stages'][0]['lessons'][0]['id']
    seed_reference_snapshot(settings.database_path, pid)
    self.assertEqual(client.get('/api/v1/gamification').json()['xp'],0)
    self.assertEqual(client.put('/api/v1/daily-goal',json={'lessons_per_day':2}).json()['daily_goal'],2)
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start'); url=f'/api/v1/lessons/{lesson}/submissions'
    with ThreadPoolExecutor(max_workers=4) as pool:
     responses=list(pool.map(lambda _:client.post(url,json={'answers':CORRECT_ANSWERS}),range(4)))
    self.assertTrue(all(r.status_code==200 for r in responses))
    data=client.get('/api/v1/gamification').json(); self.assertEqual(data['xp'],50); self.assertEqual(data['daily_completed'],1); self.assertEqual(data['current_streak'],1); self.assertEqual(len(data['achievements']),1)
   with TestClient(create_app(settings)) as restarted:
    restarted.cookies.update(client.cookies); self.assertEqual(restarted.get('/api/v1/gamification').json()['xp'],50)

 def test_ledger_levels_and_deleted_course_preserve_rewards(self):
  from app.services.xp import award, level_info
  from app.database.connection import connect
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); pid=path['id']; lesson=path['stages'][0]['lessons'][0]['id']
    seed_reference_snapshot(app.state.settings.database_path, path['id'])
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start'); client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':CORRECT_ANSWERS})
    with connect(settings.database_path,write=True) as db:
     owner=db.execute('SELECT guest_id FROM learning_paths WHERE id=?',(pid,)).fetchone()[0]
     self.assertTrue(award(db,owner,'test:one','test',100)); self.assertFalse(award(db,owner,'test:one','test',100))
    self.assertEqual(level_info(100),(2,0,150,0.0))
    self.assertEqual(client.get('/api/v1/gamification').json()['xp'],150)
    self.assertEqual(client.get('/api/v1/levels/history').json()[0]['level'],2)
    self.assertEqual(client.delete(f'/api/v1/learning-paths/{pid}').status_code,204)
    self.assertEqual(client.get('/api/v1/gamification').json()['xp'],150)
