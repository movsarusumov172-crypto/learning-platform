import json
import unittest
from copy import deepcopy

from engine import ProviderError, validate_public_blocks_json
from visual_experiment import generate_visual_content


class FakeProvider:
    def __init__(self, response: str) -> None:
        self.response = response
        self.user_data = ""

    async def generate(self, *, system_prompt: str, user_data: str, max_output_tokens: int) -> str:
        self.user_data = user_data
        return self.response


class VisualExperimentTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.content = {
            "layout": "sequence",
            "title": "Переменная",
            "items": [
                {"label": "Имя", "value": "score"},
                {"label": "Значение", "value": "10"},
            ],
            "caption": "Имя помогает обратиться к значению.",
        }

    async def generate(self, provider: FakeProvider) -> dict:
        return await generate_visual_content(provider, topic="Python", objective="Переменные")

    async def test_supported_layouts_and_separate_input(self) -> None:
        for layout in ("cards", "comparison", "sequence"):
            with self.subTest(layout=layout):
                self.content["layout"] = layout
                provider = FakeProvider(json.dumps(self.content, ensure_ascii=False))
                self.assertEqual(await self.generate(provider), self.content)
                self.assertEqual(json.loads(provider.user_data), {
                    "topic": "Python", "objective": "Переменные",
                })

    async def test_rejects_invalid_model_output(self) -> None:
        examples = []
        unknown = deepcopy(self.content)
        unknown["layout"] = "html"
        examples.append(unknown)
        extra = deepcopy(self.content)
        extra["answer"] = "secret"
        examples.append(extra)
        wrong_count = deepcopy(self.content)
        wrong_count["layout"] = "comparison"
        wrong_count["items"].append({"label": "Третий", "value": "3"})
        examples.append(wrong_count)
        too_long = deepcopy(self.content)
        too_long["items"][0]["value"] = "a" * 201
        examples.append(too_long)
        for example in examples:
            with self.subTest(example=example), self.assertRaises(ProviderError):
                await self.generate(FakeProvider(json.dumps(example, ensure_ascii=False)))
        for raw in ("not json", '{"layout":"cards","layout":"sequence"}'):
            with self.subTest(raw=raw), self.assertRaises(ProviderError):
                await self.generate(FakeProvider(raw))

    async def test_provider_error_is_not_converted_to_success(self) -> None:
        class UnavailableProvider:
            async def generate(self, *, system_prompt: str, user_data: str,
                               max_output_tokens: int) -> str:
                raise ProviderError("Provider unavailable")

        with self.assertRaisesRegex(ProviderError, "Provider unavailable"):
            await generate_visual_content(
                UnavailableProvider(), topic="Python", objective="Переменные"
            )

    async def test_experiment_does_not_change_approved_lesson_contract(self) -> None:
        content = await self.generate(FakeProvider(json.dumps(self.content)))
        block = {"id": "visual", "type": "visual_explanation", "content": content}
        with self.assertRaises(ValueError):
            validate_public_blocks_json(json.dumps([block]))

    async def test_rejects_invalid_context_before_provider_call(self) -> None:
        provider = FakeProvider(json.dumps(self.content))
        with self.assertRaises(ValueError):
            await generate_visual_content(provider, topic=" ", objective="Переменные")
        self.assertEqual(provider.user_data, "")
