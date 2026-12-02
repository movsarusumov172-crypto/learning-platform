import json
import unittest
from unittest.mock import AsyncMock

from practice_widgets import catalog_workspace, generate_practice_workspace
from app.ai_engine.engine import ProviderError
from app.ai_engine.catalog import LEVELS, load_diagnostic, load_lessons


class PracticeWidgetTests(unittest.IsolatedAsyncioTestCase):
    def test_all_catalog_python_exercises_have_public_workspaces(self) -> None:
        count = 0
        for level in LEVELS:
            lessons = load_lessons("programming", level)
            for difficulty in ("normal", "hard"):
                lessons.extend(load_diagnostic(
                    "programming", level, difficulty=difficulty, variant=variant,
                ) for variant in (1, 2, 3))
            for lesson in lessons:
                for block in lesson.blocks:
                    if block.type != "practice" or block.content.language != "python":
                        continue
                    widget = catalog_workspace(block.content.prompt)
                    self.assertIsNotNone(widget)
                    if block.id == "repair":
                        self.assertTrue(widget.starter_code)
                    count += 1
        self.assertEqual(count, 186)

    def test_catalog_has_broken_source_but_no_answer_for_new_program(self) -> None:
        repair = catalog_workspace("4. Практика с поддержкой. Исправь print('Привет), "
                                   "чтобы вывести Привет.")
        self.assertEqual(repair.starter_code, "print('Привет)")

    async def test_generation_returns_a_validated_public_widget(self) -> None:
        provider = AsyncMock()
        provider.generate.return_value = json.dumps({
            "kind": "python", "starter_code": "print('x)", "stdin": "",
        })
        widget = await generate_practice_workspace(provider, prompt="Исправь print('x)")
        self.assertEqual(widget.starter_code, "print('x)")
        context = json.loads(provider.generate.call_args.kwargs["user_data"])
        self.assertEqual(set(context), {"prompt"})

    async def test_generation_rejects_an_unknown_widget_or_private_fields(self) -> None:
        provider = AsyncMock()
        provider.generate.return_value = json.dumps({
            "kind": "html", "starter_code": "", "stdin": "", "rubric": "secret",
        })
        with self.assertRaises((ProviderError, ValueError)):
            await generate_practice_workspace(provider, prompt="Напиши программу")
