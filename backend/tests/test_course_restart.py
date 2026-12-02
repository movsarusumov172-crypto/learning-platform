from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from reference_snapshot import seed_reference_snapshot
from test_learning_api import CREATE_PATH, CORRECT_ANSWERS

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


class StableCourseRestartTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.settings = Settings(Path(root) / 'restart.db')
        self.client = self.enterContext(TestClient(create_app(self.settings)))
        response = self.client.post('/api/v1/learning-paths', json={
            **CREATE_PATH, 'current_level': 'intermediate', 'diagnostic_level': 'hard',
        })
        self.assertEqual(response.status_code, 201)
        self.path = response.json()
        self.path_id = self.path['id']
        self.lesson_id = self.path['stages'][0]['lessons'][0]['id']

    def test_restart_keeps_step_window_diagnostic_level_and_editor_configuration(self):
        from app.database.connection import connect

        configuration = '{"kind":"python","starter_code":"print(1)","stdin":""}'
        with connect(self.settings.database_path, write=True) as db:
            db.execute('UPDATE learning_paths SET lesson_window=5 WHERE id=?', (self.path_id,))
            db.execute(
                'INSERT INTO exercise_workspaces(lesson_id,block_id,config_json) VALUES (?,?,?)',
                (self.lesson_id, 'repair', configuration),
            )
            db.execute(
                'INSERT INTO exercise_attempts '
                '(lesson_id,block_id,fingerprint,answer_json,result_json) VALUES (?,?,?,?,?)',
                (self.lesson_id, 'repair', 'old', '{"text":"print(1)"}', '{}'),
            )
        response = self.client.post(f'/api/v1/learning-paths/{self.path_id}/restart', json={
            'confirm': True, 'request_id': 'restart-settings',
        })
        self.assertEqual(response.status_code, 200, response.text)
        restarted = response.json()
        lesson_id = restarted['stages'][0]['lessons'][0]['id']
        with connect(self.settings.database_path) as db:
            settings = db.execute(
                'SELECT diagnostic_level,lesson_window FROM learning_paths WHERE id=?',
                (restarted['id'],),
            ).fetchone()
            self.assertEqual(tuple(settings), ('hard', 5))
            self.assertEqual(db.execute(
                'SELECT config_json FROM exercise_workspaces WHERE lesson_id=?', (lesson_id,),
            ).fetchone()[0], configuration)
            self.assertEqual(db.execute(
                'SELECT count(*) FROM exercise_attempts WHERE lesson_id=?', (lesson_id,),
            ).fetchone()[0], 0)
            self.assertEqual(db.execute(
                'SELECT count(*) FROM exercise_attempts WHERE lesson_id=?', (self.lesson_id,),
            ).fetchone()[0], 1)

    def test_unfinished_course_cannot_be_restarted_as_an_empty_ready_course(self):
        from app.database.connection import connect

        with connect(self.settings.database_path, write=True) as db:
            db.execute(
                "UPDATE learning_paths SET generation_status='generating' WHERE id=?",
                (self.path_id,),
            )
        response = self.client.post(f'/api/v1/learning-paths/{self.path_id}/restart', json={
            'confirm': True, 'request_id': 'not-ready',
        })
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['error']['code'], 'course_not_ready')
        with connect(self.settings.database_path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM learning_paths').fetchone()[0], 1)
            self.assertEqual(db.execute(
                'SELECT lifecycle FROM learning_paths WHERE id=?', (self.path_id,),
            ).fetchone()[0], 'active')
