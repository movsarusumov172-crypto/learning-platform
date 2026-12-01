import ast
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pydantic import ValidationError

from app.ai_engine import catalog
from app.models.lesson import PublicLesson
from app.services.generated_lesson import validate_generated_lesson


class CatalogTests(unittest.TestCase):
    def test_complete_release_and_manifest(self) -> None:
        self.assertEqual(catalog.validate_catalog(), (12, 120, 108))
        manifest = json.loads((catalog.CATALOG_ROOT / "manifest.json").read_text("utf-8"))
        self.assertEqual(
            {(item["direction_id"], item["current_level"]) for item in manifest["programs"]},
            {(direction, level) for direction in catalog.DIRECTIONS for level in catalog.LEVELS},
        )
        for item in manifest["programs"]:
            expected = f"{item['direction_id']}/{item['current_level']}"
            self.assertEqual(item["directory"], expected)

    def test_every_lesson_has_examples_five_phases_and_three_exercises(self) -> None:
        for direction in catalog.DIRECTIONS:
            for level in catalog.LEVELS:
                lessons = catalog.load_lessons(direction, level)
                for lesson in lessons:
                    with self.subTest(lesson=lesson.id):
                        code_blocks = [block for block in lesson.blocks if block.type == "code"]
                        self.assertEqual(len(code_blocks), 3)
                        self.assertEqual(
                            [
                                block.id for block in lesson.blocks
                                if block.type in catalog.ANSWERABLE
                            ],
                            ["repair", "explain", "independent"],
                        )
                        self.assertIn("1. Цель", lesson.blocks[0].content.body)
                        self.assertIn("2. Объяснение", lesson.blocks[1].content.body)
                        self.assertIn("3. Три примера", lesson.blocks[2].content.body)
                        self.assertIn("4. Практика с поддержкой", lesson.blocks[-3].content.prompt)
                        self.assertIn("5. Самостоятельная работа", lesson.blocks[-2].content.prompt)
                        for block in code_blocks:
                            if block.content.language == "python":
                                compile(
                                    ast.parse(block.content.code), "<catalog-example>", "exec"
                                )

    def test_levels_have_different_programs_and_content(self) -> None:
        for direction in catalog.DIRECTIONS:
            titles = []
            content = []
            for level in catalog.LEVELS:
                lessons = catalog.load_lessons(direction, level)
                titles.append(tuple(lesson.title for lesson in lessons))
                content.append(tuple(lesson.blocks[1].content.body for lesson in lessons))
            self.assertEqual(len(set(titles)), 3)
            self.assertEqual(len(set(content)), 3)

    def test_lessons_fit_existing_generated_lesson_boundary(self) -> None:
        for direction in catalog.DIRECTIONS:
            for level in catalog.LEVELS:
                records = catalog.load_lesson_assessments(direction, level)
                for lesson in catalog.load_lessons(direction, level):
                    with self.subTest(lesson=lesson.id):
                        public = [block.model_dump(exclude_none=True) for block in lesson.blocks]
                        private = [record.model_dump() for record in records[lesson.id]]
                        blocks, checked = validate_generated_lesson(public, private)
                        self.assertEqual(len(blocks), len(lesson.blocks))
                        self.assertEqual(len(checked), 3)

    def test_every_difficulty_has_twenty_one_distinct_questions(self) -> None:
        for direction in catalog.DIRECTIONS:
            for level in catalog.LEVELS:
                question_sets = []
                for difficulty in catalog.DIFFICULTIES:
                    prompts = set()
                    for variant in range(1, 4):
                        lesson = catalog.load_diagnostic(
                            direction, level, difficulty=difficulty, variant=variant
                        )
                        self.assertEqual(len(lesson.blocks), 7)
                        records = catalog.load_diagnostic_assessments(
                            direction, level, difficulty=difficulty, variant=variant
                        )
                        self.assertEqual(
                            {item.block_id for item in records},
                            {block.id for block in lesson.blocks},
                        )
                        for block in lesson.blocks:
                            expected = "text_input" if difficulty == "easy" else "practice"
                            self.assertEqual(block.type, expected)
                            if direction == "programming" and difficulty != "easy":
                                self.assertEqual(block.content.language, "python")
                            prompts.add(block.content.prompt)
                    self.assertEqual(len(prompts), 21)
                    question_sets.append(frozenset(prompts))
                self.assertEqual(len(set(question_sets)), 3)

    def test_hard_python_does_not_use_the_old_variable_name_question(self) -> None:
        for level in catalog.LEVELS:
            for variant in range(1, 4):
                lesson = catalog.load_diagnostic(
                    "programming", level, difficulty="hard", variant=variant
                )
                for block in lesson.blocks:
                    self.assertEqual(block.type, "practice")
                    self.assertNotIn(
                        "какое имя переменной допустимо", block.content.prompt.casefold()
                    )
                self.assertTrue(any(
                    "проверк" in block.content.prompt.casefold()
                    or "тест" in block.content.prompt.casefold()
                    for block in lesson.blocks
                ))

    def test_public_payloads_do_not_contain_private_fields(self) -> None:
        forbidden = {"assessments", "criteria", "rubric", "correct_option_id", "evaluation_mode"}

        def check(value: object) -> None:
            if isinstance(value, dict):
                self.assertFalse(forbidden.intersection(value))
                for child in value.values():
                    check(child)
            elif isinstance(value, list):
                for child in value:
                    check(child)

        for direction in catalog.DIRECTIONS:
            for level in catalog.LEVELS:
                check(catalog.load_program(direction, level).model_dump())
                for lesson in catalog.load_lessons(direction, level):
                    check(lesson.to_public_payload())
                for difficulty in catalog.DIFFICULTIES:
                    for variant in range(1, 4):
                        check(catalog.load_diagnostic(
                            direction, level, difficulty=difficulty, variant=variant
                        ).to_public_payload())

    def test_invalid_selector_cannot_read_arbitrary_files(self) -> None:
        for direction, level in (
            ("../..", "beginner"), ("programming", "../../.."), ("unknown", "beginner")
        ):
            with self.subTest(direction=direction, level=level), self.assertRaises(ValueError):
                catalog.load_program(direction, level)
        for variant in (0, 4, True, 1.0, "1"):
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                catalog.load_diagnostic(
                    "programming", "beginner", difficulty="hard", variant=variant
                )
        with self.assertRaises(ValueError):
            catalog.load_diagnostic("programming", "beginner", difficulty="unknown", variant=1)

    def test_corrupt_json_and_duplicate_keys_are_not_replaced_with_defaults(self) -> None:
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "programming" / "beginner"
            directory.mkdir(parents=True)
            target = directory / "program.json"
            for value in ("[", '{"title":"one","title":"two"}'):
                target.write_text(value, encoding="utf-8")
                with patch.object(catalog, "CATALOG_ROOT", Path(temporary)):
                    with self.assertRaises(ValueError):
                        catalog.load_program("programming", "beginner")

    def test_missing_and_duplicate_private_assessments_fail_validation(self) -> None:
        lesson = catalog.load_lessons("programming", "beginner")[0]
        records = catalog.load_lesson_assessments("programming", "beginner")[lesson.id]
        for changed in (records[:-1], records + records[:1]):
            with self.assertRaises(ValueError):
                catalog._check_assessments(lesson, changed)
        blank = deepcopy(records)
        blank[0].criteria = {"rubric": " "}
        with self.assertRaises(ValueError):
            catalog._check_assessments(lesson, blank)

    def test_private_data_cannot_be_inserted_into_public_lesson(self) -> None:
        lesson = catalog.load_lessons("programming", "beginner")[0].to_public_payload()
        lesson["assessments"] = []
        with self.assertRaises(ValidationError):
            PublicLesson.model_validate(lesson)


if __name__ == "__main__":
    unittest.main()
