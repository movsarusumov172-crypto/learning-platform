import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient
from app.config import Settings
from app.database.connection import connect
from app.main import create_app
from app.services.published_engine import PublishedEngineCourse, find_engine_dir, load_published_module

COURSE = {"title": "English", "stages": [{"title": "Basics", "lessons": [
    {"title": "First", "objective": "Learn words"}, {"title": "Second", "objective": "Use words"}]}]}
LESSON = {"blocks": [
    {"id": "theory", "type": "theory", "content": {"format": "markdown", "body": "Study"}},
    {"id": "choice", "type": "multiple_choice", "content": {"prompt": "Choose", "options": [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}]}},
    {"id": "text", "type": "text_input", "content": {"prompt": "Explain"}},
    {"id": "practice", "type": "practice", "content": {"prompt": "Practice"}},
], "assessments": [
    {"block_id": "choice", "evaluation_mode": "choice", "criteria": {"expected": "a"}},
    {"block_id": "text", "evaluation_mode": "semantic", "criteria": {"rubric": "PRIVATE_RUBRIC"}},
    {"block_id": "practice", "evaluation_mode": "semantic", "criteria": {"rubric": "PRIVATE_RUBRIC"}},
]}

class Provider:
    def __init__(self, error):
        self.error, self.fail, self.calls = error, False, []

    async def generate(self, *, system_prompt, user_data, max_output_tokens):
        data = json.loads(user_data)
        self.calls.append(data)
        if self.fail:
            raise self.error("PRIVATE_PROVIDER_ERROR")
        if "criteria" in data:
            return '{"is_correct": true}'
        if "lesson_title" in data:
            return json.dumps(LESSON)
        return json.dumps(COURSE)

class GeneratedCourseTests(TestCase):
    def setUp(self):
        self.root = self.enterContext(TemporaryDirectory())
        self.settings = Settings(Path(self.root) / "test.sqlite3")
        folder = find_engine_dir()
        module = load_published_module(folder)
        self.provider = Provider(module.ProviderError)
        self.engine = PublishedEngineCourse(module, self.provider, folder / "python_first_lesson.blocks.json")
        self.client = self.enterContext(TestClient(create_app(self.settings, engine=self.engine)))
        self.payload = {"custom_topic": "English", "current_level": "beginner", "learning_goal": "Speak"}

    def test_create_complete_and_generate_next_on_demand(self):
        created = self.client.post('/api/v1/learning-paths', json=self.payload)
        self.assertEqual(created.status_code, 201, created.text)
        path = created.json(); first, second = path['stages'][0]['lessons']
        self.assertEqual(len(self.provider.calls), 2)
        url = f"/api/v1/learning-paths/{path['id']}/lessons"
        opened = self.client.post(f"{url}/{first['id']}/start")
        self.assertEqual(opened.status_code, 200)
        self.assertNotIn('PRIVATE_RUBRIC', opened.text)
        answers = {"answers": [{"block_id": "choice", "value": {"option_id": "a"}}, {"block_id": "text", "value": {"text": "Yes"}}, {"block_id": "practice", "value": {"text": "Yes"}}]}
        submitted = self.client.post(f"/api/v1/lessons/{first['id']}/submissions", json=answers)
        self.assertEqual(submitted.status_code, 200, submitted.text)
        self.assertEqual(submitted.json()['status'], 'completed')
        self.assertEqual(len(self.provider.calls), 4)
        self.assertEqual(self.client.post(f"/api/v1/lessons/{first['id']}/submissions", json=answers).json(), submitted.json())
        self.assertEqual(len(self.provider.calls), 4)
        self.provider.fail = True
        failure = self.client.post(f"{url}/{second['id']}/start")
        self.assertEqual(failure.status_code, 503)
        self.assertNotIn('PRIVATE_PROVIDER_ERROR', failure.text)
        self.assertEqual(self.client.get(f"/api/v1/learning-paths/{path['id']}").json()['stages'][0]['lessons'][1]['status'], 'available')
        self.provider.fail = False
        self.assertEqual(self.client.post(f"{url}/{second['id']}/start").status_code, 200)
        call_count = len(self.provider.calls)
        self.assertEqual(self.client.post(f"{url}/{second['id']}/start").status_code, 200)
        self.assertEqual(len(self.provider.calls), call_count)
        with TestClient(create_app(self.settings, engine=self.engine)) as stranger:
            self.assertEqual(stranger.post(f"{url}/{second['id']}/start").status_code, 401)
        self.assertEqual(self.client.get(f"/api/v1/learning-paths/{path['id']}/progress").json()['completed_lessons'], 1)

    def test_failure_does_not_save_path(self):
        self.provider.fail = True
        response = self.client.post('/api/v1/learning-paths', json=self.payload)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('PRIVATE_PROVIDER_ERROR', response.text)
        with connect(self.settings.database_path) as connection:
            self.assertEqual(connection.execute('SELECT count(*) FROM learning_paths').fetchone()[0], 0)

    def test_first_lesson_failure_does_not_save_plan(self):
        original = self.provider.generate
        async def fail_lesson(**kwargs):
            if "lesson_title" in json.loads(kwargs["user_data"]):
                raise self.provider.error("PRIVATE_PROVIDER_ERROR")
            return await original(**kwargs)
        self.provider.generate = fail_lesson
        response = self.client.post('/api/v1/learning-paths', json=self.payload)
        self.assertEqual(response.status_code, 503)
        with connect(self.settings.database_path) as connection:
            self.assertEqual(connection.execute('SELECT count(*) FROM learning_paths').fetchone()[0], 0)

    def test_generation_busy_fails_without_creating_course(self):
        self.engine._slots.acquire(); self.engine._slots.acquire()
        try:
            response=self.client.post('/api/v1/learning-paths',json=self.payload)
            self.assertEqual(response.status_code,503)
            self.assertEqual(response.json()['error']['code'],'generation_unavailable')
            with connect(self.settings.database_path) as connection:
                self.assertEqual(connection.execute('SELECT count(*) FROM learning_paths').fetchone()[0],0)
        finally:
            self.engine._slots.release(); self.engine._slots.release()
