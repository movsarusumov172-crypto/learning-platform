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
    data=client.get('/api/v1/gamification').json(); self.assertEqual(data['xp'],10); self.assertEqual(data['daily_completed'],1); self.assertEqual(data['current_streak'],1); self.assertEqual(len(data['achievements']),1)
   with TestClient(create_app(settings)) as restarted:
    restarted.cookies.update(client.cookies); self.assertEqual(restarted.get('/api/v1/gamification').json()['xp'],10)
