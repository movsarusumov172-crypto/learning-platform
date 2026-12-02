import json
import io
import unittest
import urllib.error
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from engine import SAFE_HINT, ProviderError, TookenProvider, evaluate_answer
from engine import generate_course, generate_diagnostic_lesson, generate_followup_exercise
from engine import generate_hint, generate_lesson, summarize_result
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
    async def test_assessment_reserves_budget_for_provider_reasoning(self) -> None:
        class ReasoningProvider:
            async def generate(
                self, *, system_prompt: str, user_data: str, max_output_tokens: int
            ) -> str:
                if max_output_tokens <= 128:
                    raise ProviderError("Provider response was incomplete")
                return '{"is_correct": true}'

        result = await evaluate_answer(
            ReasoningProvider(), question="Объясни ошибку кода", answer="Объяснение",
            criteria="Верно объяснена причина ошибки.",
        )
        self.assertTrue(result)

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


class GeneratedLessonTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.lesson = {
            "blocks": [
                {
                    "id": "theory", "type": "theory",
                    "content": {"format": "markdown", "body": "Тема"},
                },
                {"id": "choice", "type": "multiple_choice", "content": {
                    "prompt": "Выбери", "options": [{"id": "a", "text": "Да"}],
                }},
                {"id": "text", "type": "text_input", "content": {"prompt": "Объясни"}},
                {"id": "practice", "type": "practice", "content": {"prompt": "Примени"}},
            ],
            "assessments": [
                {"block_id": "choice", "evaluation_mode": "choice", "criteria": {"expected": "a"}},
                {
                    "block_id": "text", "evaluation_mode": "semantic",
                    "criteria": {"rubric": "Смысл"},
                },
                {
                    "block_id": "practice", "evaluation_mode": "semantic",
                    "criteria": {"rubric": "Смысл"},
                },
            ],
        }

    async def generate(self, lesson: dict) -> dict:
        return await generate_lesson(
            FakeProvider(json.dumps(lesson, ensure_ascii=False)), topic="Английский",
            goal="Общение", level="beginner", course_title="Курс", stage_title="Начало",
            lesson_title="Приветствие", lesson_objective="Поздороваться",
        )

    async def test_returns_public_blocks_and_separate_assessments(self) -> None:
        self.assertEqual(await self.generate(self.lesson), self.lesson)

    async def test_accepts_json_in_markdown_fence(self) -> None:
        raw = "```json\n" + json.dumps(self.lesson, ensure_ascii=False) + "\n```"
        result = await generate_lesson(
            FakeProvider(raw), topic="Английский", goal="Общение", level="beginner",
            course_title="Курс", stage_title="Начало", lesson_title="Приветствие",
            lesson_objective="Поздороваться",
        )
        self.assertEqual(result, self.lesson)

    async def test_rejects_missing_theory_and_private_records(self) -> None:
        missing_theory = deepcopy(self.lesson)
        missing_theory["blocks"].pop(0)
        missing_record = deepcopy(self.lesson)
        missing_record["assessments"].pop()
        for lesson in (missing_theory, missing_record):
            with self.subTest(lesson=lesson), self.assertRaises(ProviderError):
                await self.generate(lesson)

    async def test_rejects_invalid_choice_and_public_answer(self) -> None:
        invalid_choice = deepcopy(self.lesson)
        invalid_choice["assessments"][0]["criteria"]["expected"] = "missing"
        public_answer = deepcopy(self.lesson)
        public_answer["blocks"][1]["content"]["answer"] = "a"
        for lesson in (invalid_choice, public_answer):
            with self.subTest(lesson=lesson), self.assertRaises(ProviderError):
                await self.generate(lesson)


class DiagnosticGenerationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.draft = {
            "blocks": [
                {
                    "id": f"block-{number}",
                    "type": "text_input",
                    "content": {"prompt": f"Вопрос {number}"},
                }
                for number in range(7)
            ],
            "assessments": [
                {"block_id": f"block-{number}", "criteria": "Критерий", "correct_option_id": None}
                for number in range(7)
            ],
        }

    async def generate(self, draft: dict, level: str = "hard", lesson_number: int = 1) -> dict:
        provider = FakeProvider(json.dumps(draft, ensure_ascii=False))
        return await generate_diagnostic_lesson(
            provider, topic="Python", goal="Вывод", level=level, lesson_number=lesson_number
        )

    async def test_accepts_seven_blocks_with_separate_private_assessments(self) -> None:
        for level in ("easy", "normal", "hard"):
            with self.subTest(level=level):
                self.assertEqual(await self.generate(self.draft, level=level), self.draft)

    async def test_rejects_wrong_count_and_missing_or_duplicate_assessment(self) -> None:
        too_few = deepcopy(self.draft)
        too_few["blocks"].pop()
        missing = deepcopy(self.draft)
        missing["assessments"].pop()
        duplicate = deepcopy(self.draft)
        duplicate["assessments"][1]["block_id"] = "block-0"
        for draft in (too_few, missing, duplicate):
            with self.subTest(draft=draft), self.assertRaises(ProviderError):
                await self.generate(draft)

    async def test_validates_choice_answer_against_public_options(self) -> None:
        self.draft["blocks"][0] = {
            "id": "block-0", "type": "multiple_choice",
            "content": {"prompt": "?", "options": [{"id": "a", "text": "A"}]},
        }
        self.draft["assessments"][0]["correct_option_id"] = "a"
        self.assertEqual(await self.generate(self.draft), self.draft)
        self.draft["assessments"][0]["correct_option_id"] = "wrong"
        with self.assertRaises(ProviderError):
            await self.generate(self.draft)

    async def test_rejects_repeated_questions(self) -> None:
        self.draft["blocks"][1]["content"]["prompt"] = "  ВОПРОС 0  "
        with self.assertRaises(ProviderError):
            await self.generate(self.draft)

    async def test_rejects_explicit_answer_in_public_prompt(self) -> None:
        for question in ("Сколько будет 2 + 2? Ответ: 4", "What is 2 + 2? The answer is 4."):
            self.draft["blocks"][0]["content"]["prompt"] = question
            with self.subTest(question=question), self.assertRaises(ProviderError):
                await self.generate(self.draft)

    async def test_rejects_questions_repeated_from_earlier_lessons(self) -> None:
        provider = FakeProvider(json.dumps(self.draft, ensure_ascii=False))
        with self.assertRaises(ProviderError):
            await generate_diagnostic_lesson(
                provider, topic="Python", goal="Вывод", level="normal", lesson_number=2,
                previous_questions=("  ВОПРОС 0  ",),
            )

    async def test_rejects_nonanswerable_blocks_and_private_public_fields(self) -> None:
        self.draft["blocks"][0] = {
            "id": "block-0", "type": "theory", "content": {"format": "markdown", "body": "x"},
        }
        with self.assertRaises(ProviderError):
            await self.generate(self.draft)
        self.draft["blocks"][0] = {
            "id": "block-0", "type": "text_input", "content": {"prompt": "?", "answer": "x"},
        }
        with self.assertRaises(ProviderError):
            await self.generate(self.draft)

    async def test_rejects_unknown_level_or_lesson_number(self) -> None:
        with self.assertRaises(ValueError):
            await self.generate(self.draft, level="advanced")
        for lesson_number in (0, 4, True, 1.0):
            with self.subTest(lesson_number=lesson_number), self.assertRaises(ValueError):
                await self.generate(self.draft, lesson_number=lesson_number)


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

    async def test_corrected_answer_preserves_earlier_error_for_summary(self) -> None:
        self.attempts.append({**self.attempts[0], "answer": "Первая", "is_correct": True})
        provider = FakeProvider(json.dumps(self.summary, ensure_ascii=False))
        result = await summarize_result(provider, objective="Порядок", attempts=self.attempts)
        self.assertEqual(result["focus_block_id"], "order")
        self.assertEqual(json.loads(provider.user_data)["attempts"], self.attempts)


class TookenProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_routerai_configuration_sends_key_and_requested_model(self) -> None:
        settings = {
            "LEARNING_LLM_PROVIDER": "routerai", "ROUTERAI_API_KEY": "test-routerai-key",
            "ROUTERAI_MODEL": "~deepseek/deepseek-v4-flash-latest",
        }
        with patch.dict("os.environ", settings, clear=True):
            provider = TookenProvider.from_environment(timeout=90)
        body = b'{"choices":[{"finish_reason":"stop","message":{"content":"ok"}}]}'
        with patch("engine.urllib.request.build_opener") as create_opener:
            create_opener.return_value.open.return_value = io.BytesIO(body)
            self.assertEqual(await provider.generate(
                system_prompt="rules", user_data="data", max_output_tokens=1024
            ), "ok")
        request = create_opener.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://routerai.ru/api/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-routerai-key")
        self.assertEqual(json.loads(request.data)["model"], settings["ROUTERAI_MODEL"])
        self.assertEqual(json.loads(request.data)["reasoning"], {"enabled": False})
        self.assertEqual(create_opener.return_value.open.call_args.kwargs["timeout"], 90)

    def test_routerai_requires_its_own_key(self) -> None:
        settings = {"LEARNING_LLM_PROVIDER": "routerai", "TOOKEN_API_KEY": "other-key"}
        with patch.dict("os.environ", settings, clear=True):
            with self.assertRaises(ValueError):
                TookenProvider.from_environment()

    async def test_vsellm_configuration_uses_its_own_endpoint_and_model(self) -> None:
        settings = {"LEARNING_LLM_PROVIDER": "vsellm", "VSELLM_API_KEY": "test"}
        with patch.dict("os.environ", settings, clear=True):
            provider = TookenProvider.from_environment()
        body = b'{"choices":[{"finish_reason":"stop","message":{"content":"ok"}}]}'
        with patch("engine.urllib.request.build_opener") as create_opener:
            create_opener.return_value.open.return_value = io.BytesIO(body)
            self.assertEqual(await provider.generate(
                system_prompt="rules", user_data="data", max_output_tokens=10
            ), "ok")
        request = create_opener.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.vsellm.ru/v1/chat/completions")
        self.assertEqual(json.loads(request.data)["model"], "google/gemini-3.8-flash")

    def test_unknown_provider_is_rejected(self) -> None:
        with patch.dict("os.environ", {"LEARNING_LLM_PROVIDER": "unknown"}, clear=True):
            with self.assertRaises(ValueError):
                TookenProvider.from_environment()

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
        self.assertNotIn("reasoning", payload)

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
