from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from fastapi.testclient import TestClient
from app.config import Settings, MailSettings
from app.main import create_app
from test_learning_api import CREATE_PATH, CORRECT_ANSWERS

class NewFeaturesAccountTests(TestCase):
 def test_guest_registration_preserves_new_features(self):
  with TemporaryDirectory() as root:
   settings=Settings(Path(root)/'test.db',auth_secret='test-only-auth-hmac-value-for-fixtures',mail=MailSettings(mode='test'))
   app=create_app(settings)
   with TestClient(app) as client:
    path=client.post('/api/v1/learning-paths',json=CREATE_PATH).json(); pid=path['id']; lesson=path['stages'][0]['lessons'][0]['id']
    client.put('/api/v1/daily-goal',json={'lessons_per_day':2}); client.put(f'/api/v1/lessons/{lesson}/favorite')
    client.post(f'/api/v1/learning-paths/{pid}/time',json={'request_id':'one','seconds':42})
    client.post(f'/api/v1/learning-paths/{pid}/lessons/{lesson}/start'); client.post(f'/api/v1/lessons/{lesson}/submissions',json={'answers':CORRECT_ANSWERS})
    before=client.get('/api/v1/dashboard').json(); favorites=client.get('/api/v1/favorites').json()
    csrf=client.get('/api/v1/auth/csrf').json()['csrf_token']
    password='Development password 42'; email='student@example.com'
    result=client.post('/api/v1/auth/register',headers={'X-CSRF-Token':csrf},json={'name':'Student','email':email,'password':password,'password_confirmation':password})
    self.assertEqual(result.status_code,202,result.text)
    code=app.state.auth_service.mailer.outbox[-1].code
    csrf=client.get('/api/v1/auth/csrf').json()['csrf_token']
    result=client.post('/api/v1/auth/verify-email',headers={'X-CSRF-Token':csrf},json={'email':email,'code':code})
    self.assertEqual(result.status_code,200,result.text)
    self.assertEqual(client.get('/api/v1/dashboard').json(),before)
    self.assertEqual(client.get('/api/v1/favorites').json(),favorites)
    self.assertEqual(client.put('/api/v1/daily-goal',json={'lessons_per_day':3}).status_code,403)
    csrf=client.get('/api/v1/auth/csrf').json()['csrf_token']
    self.assertEqual(client.put('/api/v1/daily-goal',headers={'X-CSRF-Token':csrf},json={'lessons_per_day':3}).json()['daily_goal'],3)
