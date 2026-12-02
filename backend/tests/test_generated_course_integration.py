import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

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
ANSWERS = {"answers": [
    {"block_id": "choice", "value": {"option_id": "a"}},
    {"block_id": "text", "value": {"text": "Yes"}},
    {"block_id": "practice", "value": {"text": "Yes"}},
]}


class Provider:
    def __init__(self, error):
        self.error, self.fail, self.calls = error, False, []
        self.failing_objectives: set[str] = set()

    async def generate(self, *, system_prompt, user_data, max_output_tokens):
        data = json.loads(user_data)
        self.calls.append(data)
        if self.fail or data.get("lesson_objective") in self.failing_objectives:
            raise self.error("PRIVATE_PROVIDER_ERROR")
        if "criteria" in data:
            return '{"is_correct": true}'
        if "lesson_title" in data:
            return json.dumps(LESSON)
        return json.dumps(COURSE)


def run_now(job):
    """Run background course work inline, so each test sees its finished result."""
    job()


class GeneratedCourseTests(TestCase):
    def setUp(self):
        self.root = self.enterContext(TemporaryDirectory())
        self.settings = Settings(Path(self.root) / "test.sqlite3")
        folder = find_engine_dir()
        module = load_published_module(folder)
        self.provider = Provider(module.ProviderError)
        self.engine = PublishedEngineCourse(module, self.provider, folder / "python_first_lesson.blocks.json")
        self.client = self.enterContext(TestClient(
            create_app(self.settings, engine=self.engine, run_in_background=run_now),
        ))
        self.payload = {"custom_topic": "English", "current_level": "beginner", "learning_goal": "Speak"}

    def create(self):
        created = self.client.post('/api/v1/learning-paths', json=self.payload)
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()['status'], 'generating')
        self.assertNotIn('PRIVATE_PROVIDER_ERROR', created.text)
        return self.client.get(f"/api/v1/learning-paths/{created.json()['id']}").json()

    def count(self, table):
        with connect(self.settings.database_path) as connection:
            return connection.execute(f'SELECT count(*) FROM {table}').fetchone()[0]

    def test_create_complete_and_generate_next_on_demand(self):
        # The second lesson cannot be written ahead, so opening it must generate it.
        self.provider.failing_objectives = {"Use words"}
        path = self.create()
        self.assertEqual(path['status'], 'active')
        first, second, _exam = path['stages'][0]['lessons']
        url = f"/api/v1/learning-paths/{path['id']}/lessons"
        opened = self.client.post(f"{url}/{first['id']}/start")
        self.assertEqual(opened.status_code, 200)
        self.assertNotIn('PRIVATE_RUBRIC', opened.text)
        submitted = self.client.post(f"/api/v1/lessons/{first['id']}/submissions", json=ANSWERS)
        self.assertEqual(submitted.status_code, 200, submitted.text)
        self.assertEqual(submitted.json()['status'], 'completed')
        calls = len(self.provider.calls)
        self.assertEqual(self.client.post(f"/api/v1/lessons/{first['id']}/submissions", json=ANSWERS).json(), submitted.json())
        self.assertEqual(len(self.provider.calls), calls)
        failure = self.client.post(f"{url}/{second['id']}/start")
        self.assertEqual(failure.status_code, 503)
        self.assertEqual(failure.json()['error']['code'], 'generation_unavailable')
        self.assertNotIn('PRIVATE_PROVIDER_ERROR', failure.text)
        self.assertEqual(self.client.get(f"/api/v1/learning-paths/{path['id']}").json()['stages'][0]['lessons'][1]['status'], 'available')
        self.provider.failing_objectives = set()
        self.assertEqual(self.client.post(f"{url}/{second['id']}/start").status_code, 200)
        call_count = len(self.provider.calls)
        self.assertEqual(self.client.post(f"{url}/{second['id']}/start").status_code, 200)
        self.assertEqual(len(self.provider.calls), call_count)
        with TestClient(create_app(self.settings, engine=self.engine)) as stranger:
            self.assertEqual(stranger.post(f"{url}/{second['id']}/start").status_code, 401)
        self.assertEqual(self.client.get(f"/api/v1/learning-paths/{path['id']}/progress").json()['completed_lessons'], 1)

    def test_provider_failure_marks_course_failed_without_a_plan(self):
        self.provider.fail = True
        path = self.create()
        self.assertEqual(path['status'], 'failed')
        self.assertEqual(path['stages'], [])
        self.assertEqual([self.count(table) for table in ('stages', 'lessons', 'lesson_blocks')], [0, 0, 0])

    def test_first_lesson_failure_does_not_save_plan(self):
        self.provider.failing_objectives = {"Learn words"}
        path = self.create()
        self.assertEqual(path['status'], 'failed')
        self.assertEqual([self.count(table) for table in ('stages', 'lessons', 'lesson_blocks')], [0, 0, 0])

    def test_busy_generation_slots_fail_the_course_after_waiting(self):
        self.engine._generation_slots.acquire(); self.engine._generation_slots.acquire()
        try:
            with patch("app.services.published_engine.GENERATION_SLOT_WAIT_SECONDS", 0.05):
                path = self.create()
            self.assertEqual(path['status'], 'failed')
            self.assertEqual(self.provider.calls, [])
            self.assertEqual(self.count('stages'), 0)
        finally:
            self.engine._generation_slots.release(); self.engine._generation_slots.release()

    def test_grading_works_while_background_generation_holds_its_slots(self):
        # Regression: generation used to share grading's two slots, so building one course
        # made every learner's answer check fail with assessment_unavailable.
        path = self.create()
        first = path['stages'][0]['lessons'][0]
        url = f"/api/v1/learning-paths/{path['id']}/lessons"
        self.assertEqual(self.client.post(f"{url}/{first['id']}/start").status_code, 200)
        self.engine._generation_slots.acquire(); self.engine._generation_slots.acquire()
        try:
            submitted = self.client.post(f"/api/v1/lessons/{first['id']}/submissions", json=ANSWERS)
        finally:
            self.engine._generation_slots.release(); self.engine._generation_slots.release()
        self.assertEqual(submitted.status_code, 200, submitted.text)
        self.assertEqual(submitted.json()['status'], 'completed')
