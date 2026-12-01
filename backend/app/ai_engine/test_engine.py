import json
import io
import unittest
import urllib.error
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from engine import SAFE_HINT, ProviderError, TookenProvider, evaluate_answer
from engine import generate_course, generate_followup_exercise, generate_hint, summarize_result
from engine import validate_public_blocks_json


LESSON_PATH = Path(__file__).with_name("python_first_lesson.blocks.json")


class PublicBlocksValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lesson_json = LESSON_PATH.read_text(encoding="utf-8")
        self.blocks = json.loads(self.lesson_json)

    def test_first_lesson_has_four_answerable_blocks(self) -> None:
        blocks = validate_public_blocks_json(self.lesson_json)
        answerable = {"multiple_choice", "text_input", "practice"}
        self.assertEqual(sum(block["type"] in answerable for block in blocks), 4)
        self.assertEqual(blocks[0]["id"], "intro-theory")
        self.assertEqual(blocks[-1]["id"], "intro-practice")

    def test_rejects_malformed_json_and_duplicate_keys(self) -> None:
        for raw in ('[', '[{"id":"one","id":"two"}]'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate_public_blocks_json(raw)

    def test_rejects_unknown_type_and_duplicate_block_id(self) -> None:
        unknown = deepcopy(self.blocks)
        unknown[0]["type"] = "video"
        duplicate = deepcopy(self.blocks)
        duplicate[1]["id"] = duplicate[0]["id"]
        for blocks in (unknown, duplicate):
            with self.subTest(blocks=blocks), self.assertRaises(ValueError):
                validate_public_blocks_json(json.dumps(blocks))

    def test_rejects_private_fields_in_public_content(self) -> None:
        choice = next(block for block in self.blocks if block["id"] == "intro-output-choice")
        choice["content"]["correct_option_id"] = "a"
        with self.assertRaises(ValueError):
            validate_public_blocks_json(json.dumps(self.blocks))

    def test_rejects_invalid_options_and_optional_fields(self) -> None:
        duplicate = deepcopy(self.blocks)
        choice = next(block for block in duplicate if block["id"] == "intro-output-choice")
        options = choice["content"]["options"]
        options[1]["id"] = options[0]["id"]
        wrong_type = deepcopy(self.blocks)
        text_input = next(block for block in wrong_type if block["id"] == "intro-explain")
        text_input["content"]["multiline"] = "true"
        for blocks in (duplicate, wrong_type):
            with self.subTest(blocks=blocks), self.assertRaises(ValueError):
                validate_public_blocks_json(json.dumps(blocks))

    def test_accepts_all_contract_block_types(self) -> None:
        blocks = validate_public_blocks_json(self.lesson_json)
        self.assertEqual(
            {block["type"] for block in blocks},
            {"theory", "code", "multiple_choice", "text_input", "practice"},
        )


class FakeProvider:
    def __init__(self, response: str) -> None:
        self.response = response
        self.user_data = ""

    async def generate(self, *, system_prompt: str, user_data: str, max_output_tokens: int) -> str:
        self.user_data = user_data
        return self.response


class HintProvider:
    def __init__(self, hint: str, review: str) -> None:
        self.responses = iter((hint, review))
        self.inputs: list[dict] = []

    async def generate(self, *, system_prompt: str, user_data: str, max_output_tokens: int) -> str:
        self.inputs.append(json.loads(user_data))
        return next(self.responses)


class LearningOperationTests(unittest.IsolatedAsyncioTestCase):
    async def test_course_validates_draft(self) -> None:
        response = {
            "title": "Python",
            "stages": [{"title": "Основы", "lessons": [{"title": "Вывод", "objective": "print"}]}],
        }
        provider = FakeProvider(json.dumps(response))
        result = await generate_course(provider, topic="Python", goal="Научиться", level="beginner")
        self.assertEqual(result, response)
        provider.response = '{"title":"Python","stages":[]}'
        with self.assertRaises(ProviderError):
            await generate_course(provider, topic="Python", goal="Научиться", level="beginner")

    async def test_assessment_rejects_non_boolean_and_extra_fields(self) -> None:
        provider = FakeProvider('{"is_correct": true}')
        self.assertTrue(await evaluate_answer(
            provider, question="Вопрос", answer="Ответ", criteria="Критерий"
        ))
        for response in ('{"is_correct":"true"}', '{"is_correct":true,"answer":"secret"}'):
            provider.response = response
            with self.assertRaises(ProviderError):
                await evaluate_answer(
                    provider, question="Вопрос", answer="Ответ", criteria="Критерий"
                )

    async def test_hint_contains_only_question_and_answer_in_input(self) -> None:
        provider = HintProvider('{"hint":"С чего стоит начать?"}', '{"safe":true}')
        hint = await generate_hint(provider, question="Вопрос", answer="Ответ")
        self.assertEqual(hint, "С чего стоит начать?")
        self.assertEqual(set(provider.inputs[0]), {"question", "answer"})
        self.assertEqual(set(provider.inputs[1]), {"question", "answer", "hint"})

    async def test_hint_rejected_by_review_uses_generic_fallback(self) -> None:
        provider = HintProvider('{"hint":"Ответ — 42."}', '{"safe":false}')
        hint = await generate_hint(provider, question="Сколько?", answer="Не знаю")
        self.assertEqual(hint, SAFE_HINT)

    async def test_invalid_hint_or_review_is_not_returned(self) -> None:
        provider = HintProvider("not json", '{"safe":true}')
        with self.assertRaises(ProviderError):
            await generate_hint(provider, question="Вопрос", answer="Ответ")
        provider = HintProvider('{"hint":"Ответ — 42."}', '{"safe":"yes"}')
        with self.assertRaises(ProviderError):
            await generate_hint(provider, question="Вопрос", answer="Ответ")


class AdaptationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.attempts = [{
            "block_id": "order",
            "question": "Какая строка появится первой?",
            "answer": "Вторая",
            "is_correct": False,
        }]
        self.summary = {
            "feedback": "В этой попытке порядок вывода определён неверно.",
            "difficulty": "Возможно, нужно повторить порядок команд.",
            "focus_block_id": "order",
        }

    async def test_summary_and_followup_use_failed_attempt(self) -> None:
        summary_provider = FakeProvider(json.dumps(self.summary, ensure_ascii=False))
        summary = await summarize_result(
            summary_provider, objective="Понять порядок команд", attempts=self.attempts
        )
        result = {
            "block": {"id": "new", "type": "practice", "content": {"prompt": "Напиши код."}},
            "private_criteria": "Две команды в нужном порядке.",
        }
        provider = FakeProvider(json.dumps(result, ensure_ascii=False))
        exercise = await generate_followup_exercise(
            provider, objective="Понять порядок команд", summary=summary, attempts=self.attempts
        )
        self.assertEqual(exercise, result)
        self.assertEqual(json.loads(provider.user_data)["source_attempt"], self.attempts[0])
        self.assertNotIn("private_criteria", exercise["block"])

    async def test_no_errors_produces_no_followup(self) -> None:
        self.attempts[0]["is_correct"] = True
        summary = {"feedback": "Ответ верный.", "difficulty": None, "focus_block_id": None}
        provider = FakeProvider(json.dumps(summary, ensure_ascii=False))
        result = await summarize_result(provider, objective="Порядок", attempts=self.attempts)
        exercise = await generate_followup_exercise(
            provider, objective="Порядок", summary=result, attempts=self.attempts
        )
        self.assertIsNone(exercise)

    async def test_rejects_unknown_focus_and_missing_attempts(self) -> None:
        self.summary["focus_block_id"] = "unknown"
        provider = FakeProvider(json.dumps(self.summary, ensure_ascii=False))
        with self.assertRaises(ProviderError):
            await summarize_result(provider, objective="Порядок", attempts=self.attempts)
        with self.assertRaises(ValueError):
            await summarize_result(provider, objective="Порядок", attempts=[])

    async def test_rejects_private_fields_and_reused_id_in_followup(self) -> None:
        for block in (
            {"id": "new", "type": "practice", "content": {"prompt": "?", "answer": "secret"}},
            {"id": "order", "type": "text_input", "content": {"prompt": "?"}},
        ):
            response = {"block": block, "private_criteria": "Критерий"}
            provider = FakeProvider(json.dumps(response, ensure_ascii=False))
            with self.subTest(block=block), self.assertRaises(ProviderError):
                await generate_followup_exercise(
                    provider, objective="Порядок", summary=self.summary, attempts=self.attempts
                )

    async def test_rejects_fabricated_difficulty_when_all_answers_correct(self) -> None:
        self.attempts[0]["is_correct"] = True
        provider = FakeProvider(json.dumps(self.summary, ensure_ascii=False))
        with self.assertRaises(ProviderError):
            await summarize_result(provider, objective="Порядок", attempts=self.attempts)


class TookenProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_request_separates_system_and_user_data(self) -> None:
        provider = TookenProvider(api_key="test-key", model="test-model")
        body = b'{"choices":[{"finish_reason":"stop","message":{"content":"ok"}}]}'
        with patch("engine.urllib.request.build_opener") as create_opener:
            create_opener.return_value.open.return_value = io.BytesIO(body)
            result = await provider.generate(
                system_prompt="System rules", user_data="Learner input", max_output_tokens=10
            )
        self.assertEqual(result, "ok")
        request = create_opener.return_value.open.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(payload["messages"], [
            {"role": "system", "content": "System rules"},
            {"role": "user", "content": "Learner input"},
        ])
        self.assertEqual(payload["max_tokens"], 10)

    async def test_rejects_truncated_response(self) -> None:
        provider = TookenProvider(api_key="test-key", model="test-model")
        body = b'{"choices":[{"finish_reason":"length","message":{"content":"partial"}}]}'
        with patch("engine.urllib.request.build_opener") as create_opener:
            create_opener.return_value.open.return_value = io.BytesIO(body)
            with self.assertRaises(ProviderError):
                await provider.generate(
                    system_prompt="rules", user_data="data", max_output_tokens=10
                )

    async def test_retries_explicit_rate_limit_once(self) -> None:
        provider = TookenProvider(api_key="test-key", model="test-model")
        error = urllib.error.HTTPError("https://tooken.club", 429, "limited", {}, None)
        body = b'{"choices":[{"finish_reason":"stop","message":{"content":"ok"}}]}'
        with patch("engine.urllib.request.build_opener") as create_opener:
            create_opener.return_value.open.side_effect = [error, io.BytesIO(body)]
            with patch("engine.asyncio.sleep"):
                result = await provider.generate(
                    system_prompt="rules", user_data="data", max_output_tokens=10
                )
        self.assertEqual(result, "ok")
        self.assertEqual(create_opener.return_value.open.call_count, 2)


if __name__ == "__main__":
    unittest.main()
