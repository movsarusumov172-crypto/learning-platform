import asyncio
from copy import deepcopy
from threading import BoundedSemaphore
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock

from app.services.generated_lesson import validate_generated_lesson
from app.services.errors import ApiError
from app.services.published_engine import PublishedEngineCourse


def lesson():
    return {
        "blocks": [
            {"id": "theory", "type": "theory", "content": {"format": "markdown", "body": "Материал урока"}},
            {"id": "choice", "type": "multiple_choice", "content": {
                "prompt": "Выберите вариант", "options": [{"id": "a", "text": "Один"}, {"id": "b", "text": "Два"}],
            }},
            {"id": "text", "type": "text_input", "content": {"prompt": "Объясните ответ"}},
            {"id": "practice", "type": "practice", "content": {"prompt": "Выполните задание"}},
        ],
        "assessments": [
            {"block_id": "choice", "evaluation_mode": "choice", "criteria": {"expected": "a"}},
            {"block_id": "text", "evaluation_mode": "semantic", "criteria": {"rubric": "Критерий"}},
            {"block_id": "practice", "evaluation_mode": "semantic", "criteria": {"rubric": "Критерий"}},
        ],
    }


class ContentQualityTests(TestCase):
    def test_rejects_empty_content_and_duplicate_options(self):
        for change in ("prompt", "theory", "options", "duplicate", "blank_option"):
            draft = lesson()
            choice = draft["blocks"][1]["content"]
            if change == "prompt": choice["prompt"] = "  "
            elif change == "theory": draft["blocks"][0]["content"]["body"] = " "
            elif change == "options": choice["options"] = choice["options"][:1]
            elif change == "duplicate": choice["options"][1]["text"] = "  оДИн  "
            else: choice["options"][1]["text"] = " "
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_generated_lesson(draft["blocks"], draft["assessments"])

    def test_invalid_content_is_retried_once_and_context_is_preserved(self):
        for topic in ("Python", "Математика", "Английский язык", "История", "Биология"):
            bad = deepcopy(lesson())
            bad["blocks"][1]["content"]["options"][1]["text"] = "Один"
            generate = AsyncMock(side_effect=[bad, lesson()])
            engine = object.__new__(PublishedEngineCourse)
            engine.module = SimpleNamespace(generate_lesson=generate)
            engine.provider = object()
            engine.generation_provider = engine.provider
            blocks, _ = asyncio.run(engine._generate_valid_content(topic=topic, level="beginner"))
            self.assertEqual(len(blocks), 4)
            self.assertEqual(generate.await_count, 2)
            self.assertEqual(generate.await_args.kwargs, {"topic": topic, "level": "beginner"})

    def test_retry_limit(self):
        invalid = lesson()
        invalid["blocks"][2]["content"]["prompt"] = " "
        generate = AsyncMock(return_value=invalid)
        engine = object.__new__(PublishedEngineCourse)
        engine.module = SimpleNamespace(generate_lesson=generate)
        engine.provider = object()
        engine.generation_provider = engine.provider
        with self.assertRaises(ValueError):
            asyncio.run(engine._generate_valid_content(topic="Python"))
        self.assertEqual(generate.await_count, 2)

    def test_generation_failure_is_sanitized_and_releases_capacity(self):
        invalid = lesson()
        invalid["blocks"][2]["content"]["prompt"] = " "
        generate = AsyncMock(return_value=invalid)
        engine = object.__new__(PublishedEngineCourse)
        engine.module = SimpleNamespace(generate_lesson=generate, ProviderError=RuntimeError)
        engine.provider = object()
        engine.generation_provider = engine.provider
        engine._slots = BoundedSemaphore(2)
        # Generation has its own slots; the capacity checked below is that one.
        engine._generation_slots = engine._slots
        with self.assertRaises(ApiError) as caught:
            engine.generate_content(topic="Python")
        self.assertEqual(caught.exception.status, 503)
        self.assertEqual(caught.exception.code, "generation_unavailable")
        self.assertEqual(generate.await_count, 2)
        self.assertTrue(engine._slots.acquire(blocking=False))
        self.assertTrue(engine._slots.acquire(blocking=False))
        engine._slots.release()
        engine._slots.release()
