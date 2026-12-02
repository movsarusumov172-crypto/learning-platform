from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.database.connection import connect
from test_learning_api import CREATE_PATH, CORRECT_ANSWERS
from reference_snapshot import seed_reference_snapshot

class MistakesTests(TestCase):
 def test_retry_is_isolated_persistent_and_idempotent(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); lesson=path['stages'][0]['lessons'][0]['id']; pid=path['id']
    seed_reference_snapshot(settings.database_path, pid)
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

 def test_new_wrong_answer_after_correction_reopens_from_all_flows(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); lesson=path['stages'][0]['lessons'][0]['id']; pid=path['id']
    seed_reference_snapshot(settings.database_path, pid)
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start')
    wrong=[{'block_id':'valid-name','value':{'option_id':'a'}},*CORRECT_ANSWERS[1:]]
    client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':wrong})
    retry=f'/api/v1/lessons/{lesson}/mistakes/valid-name/attempts'
    client.post(retry,json={'request_id':'correct','value':{'option_id':'b'}})
    self.assertEqual(client.get('/api/v1/mistakes').json(),[])
    review=f'/api/v1/lessons/{lesson}/reviews/valid-name/attempts'
    self.assertEqual(client.post(review,json={'request_id':'wrong','value':{'option_id':'a'}}).status_code,200)
    self.assertEqual(len(client.get('/api/v1/mistakes').json()),1)
    self.assertEqual(client.get('/api/v1/mistakes/summary').json()['unresolved'],1)
    self.assertEqual(len(client.get('/api/v1/mistakes/training',params={'path_id':pid}).json()),1)
    self.assertEqual(client.get('/api/v1/mistakes',params={'topic':'not this topic'}).json(),[])
    client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':CORRECT_ANSWERS})
    self.assertEqual(client.get('/api/v1/mistakes').json(),[])
    self.assertEqual(client.get('/api/v1/mistakes/summary').json()['corrected'],1)
    self.assertEqual(len(client.get('/api/v1/mistakes',params={'status':'corrected'}).json()),1)

 def test_new_normal_attempt_reopens_and_keeps_source_history(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db'); app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); lesson=path['stages'][0]['lessons'][0]['id']; pid=path['id']
    seed_reference_snapshot(settings.database_path, pid)
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start'); submit=f'/api/v1/lessons/{lesson}/submissions'
    wrong=[{'block_id':'valid-name','value':{'option_id':'a'}},{'block_id':'example-name','value':{'text':'wrong'}},CORRECT_ANSWERS[2]]
    corrected=[CORRECT_ANSWERS[0],wrong[1],wrong[2]]
    self.assertEqual(client.post(submit,json={'answers':wrong,'request_id':'attempt-1'}).status_code,200)
    self.assertEqual(client.post(submit,json={'answers':corrected,'request_id':'attempt-2'}).status_code,200)
    self.assertEqual(len(client.get('/api/v1/mistakes',params={'status':'corrected'}).json()),1)
    with ThreadPoolExecutor(max_workers=4) as pool:
     responses=list(pool.map(lambda _:client.post(submit,json={'answers':wrong,'request_id':'attempt-3'}),range(4)))
    self.assertTrue(all(r.status_code==200 for r in responses))
    self.assertEqual(len(client.get('/api/v1/mistakes/training',params={'path_id':pid}).json()),2)
    history_url=f'/api/v1/lessons/{lesson}/mistakes/valid-name/history'
    response=client.get(history_url); history=response.json()
    self.assertEqual([x['is_correct'] for x in history],[False,True,False])
    self.assertEqual([x['answer']['option_id'] for x in history],['a','b','a'])
    self.assertNotIn('expected',response.text)
    self.assertEqual(client.post(submit,json={'answers':corrected,'request_id':'attempt-3'}).status_code,409)
    with TestClient(app) as stranger:
     stranger.post('/api/v1/guest-session'); self.assertEqual(stranger.get(history_url).status_code,404)
    with connect(settings.database_path) as db:
     self.assertEqual(db.execute('SELECT count(*) FROM attempts').fetchone()[0],3)

 def test_upgrade_preserves_old_events_and_marks_unrecoverable_answers(self):
  import json
  from app.database.connection import initialize_database
  from app.database.migrate import migrate, MIGRATION_DIR, MIGRATIONS
  with TemporaryDirectory() as root:
   path=Path(root)/'old.db'; initialize_database(path)
   with connect(path,write=True) as db:
    for name in MIGRATIONS[:13]: db.executescript((MIGRATION_DIR/name).read_text(encoding='utf-8'))
    db.execute('PRAGMA user_version=13')
    db.execute("INSERT INTO guest_sessions(id,token_hash,expires_at) VALUES (10,'legacy',4102444800)")
    db.execute("INSERT INTO learning_paths(id,guest_id,title,topic,current_level,learning_goal) VALUES ('p',10,'title','topic','beginner','goal')")
    db.execute("INSERT INTO stages(id,path_id,position,title) VALUES ('s','p',0,'stage')")
    db.execute("INSERT INTO lessons(id,stage_id,position,title) VALUES ('l','s',0,'lesson')")
    db.execute("INSERT INTO lesson_progress(lesson_id,status) VALUES ('l','submitted')")
    block={'id':'b','type':'text_input','content':{'prompt':'Explain'}}
    db.execute("INSERT INTO lesson_blocks(lesson_id,block_id,position,public_json) VALUES ('l','b',0,?)",(json.dumps(block),))
    db.execute("INSERT INTO assessment_records(lesson_id,block_id,private_json) VALUES ('l','b','{}')")
    result={'status':'submitted','results':[{'block_id':'b','is_correct':False,'feedback':'No','hint':None}]}
    db.execute("INSERT INTO attempts(lesson_id,request_hash,answers_json,result_json,created_at) VALUES ('l','h',?,?,100)",(json.dumps({'b':{'text':'wrong'}}),json.dumps(result)))
    retry={'lesson_id':'l','block_id':'b','is_correct':True,'feedback':'Yes','hint':None}
    db.execute("INSERT INTO mistake_retries(lesson_id,block_id,request_id,answer_hash,result_json,created_at) VALUES ('l','b','r','h',?,200)",(json.dumps(retry),))
   migrate(path)
   with connect(path) as db:
    rows=db.execute("SELECT source,is_correct,answer_json FROM answer_events WHERE lesson_id='l' ORDER BY id").fetchall()
    self.assertEqual([(r['source'],r['is_correct']) for r in rows],[('lesson',0),('mistake',1)])
    self.assertEqual(json.loads(rows[0]['answer_json']),{'text':'wrong'})
    self.assertIsNone(rows[1]['answer_json'])
    self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])

 def test_mistake_retries_reopen_and_registration_preserves_history(self):
  from app.config import MailSettings
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db',auth_secret='test-only-auth-hmac-value-for-fixtures',mail=MailSettings(mode='test'))
   app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); lesson=path['stages'][0]['lessons'][0]['id']; pid=path['id']
    seed_reference_snapshot(settings.database_path, pid)
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start')
    wrong=[{'block_id':'valid-name','value':{'option_id':'a'}},*CORRECT_ANSWERS[1:]]
    client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':wrong})
    retry=f'/api/v1/lessons/{lesson}/mistakes/valid-name/attempts'
    client.post(retry,json={'request_id':'correct','value':{'option_id':'b'}})
    self.assertEqual(client.get('/api/v1/mistakes').json(),[])
    client.post(retry,json={'request_id':'wrong-again','value':{'option_id':'a'}})
    self.assertEqual(len(client.get('/api/v1/mistakes').json()),1)
    email='learner@example.com'; password='Development password 42'
    token=client.get('/api/v1/auth/csrf').json()['csrf_token']
    self.assertEqual(client.post('/api/v1/auth/register',headers={'X-CSRF-Token':token},json={'name':'Learner','email':email,'password':password,'password_confirmation':password}).status_code,202)
    code=app.state.auth_service.mailer.outbox[-1].code
    token=client.get('/api/v1/auth/csrf').json()['csrf_token']
    self.assertEqual(client.post('/api/v1/auth/verify-email',headers={'X-CSRF-Token':token},json={'email':email,'code':code}).status_code,200)
    self.assertEqual(len(client.get('/api/v1/mistakes').json()),1)
    history=client.get(f'/api/v1/lessons/{lesson}/mistakes/valid-name/history').json()
    self.assertEqual([x['source'] for x in history],['lesson','mistake','mistake'])
    self.assertEqual([x['is_correct'] for x in history],[False,True,False])
