from copy import deepcopy
from unittest import TestCase

from app.services.generated_lesson import validate_generated_lesson


class GeneratedLessonTests(TestCase):
    def setUp(self):
        self.blocks = [
            {"id": "theory", "type": "theory", "content": {"format": "markdown", "body": "Example"}},
            {"id": "choice", "type": "multiple_choice", "content": {
                "prompt": "Choose", "options": [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}],
            }},
            {"id": "text", "type": "text_input", "content": {"prompt": "Explain"}},
            {"id": "practice", "type": "practice", "content": {"prompt": "Practice"}},
        ]
        self.records = [
            {"block_id": "choice", "evaluation_mode": "choice", "criteria": {"expected": "a"}},
            {"block_id": "text", "evaluation_mode": "semantic", "criteria": {"rubric": "Meaning"}},
            {"block_id": "practice", "evaluation_mode": "semantic", "criteria": {"rubric": "Meaning"}},
        ]

    def test_valid_generated_lesson_preserves_order(self):
        blocks, records = validate_generated_lesson(self.blocks, self.records)
        self.assertEqual([block.id for block in blocks], ["theory", "choice", "text", "practice"])
        self.assertEqual(len(records), 3)

    def test_rejects_missing_or_inconsistent_private_data(self):
        for records in (self.records[:-1], [self.records[0]] * 3):
            with self.subTest(records=records), self.assertRaises(ValueError):
                validate_generated_lesson(self.blocks, records)
        invalid = deepcopy(self.records)
        invalid[0]["criteria"]["expected"] = "missing"
        with self.assertRaises(ValueError):
            validate_generated_lesson(self.blocks, invalid)

    def test_rejects_invalid_public_content(self):
        for blocks in (self.blocks[1:], self.blocks[:-1], self.blocks + [self.blocks[-1]]):
            with self.subTest(blocks=blocks), self.assertRaises(ValueError):
                validate_generated_lesson(blocks, self.records)
        invalid = deepcopy(self.blocks)
        invalid[1]["content"]["correct_option_id"] = "a"
        with self.assertRaises(ValueError):
            validate_generated_lesson(invalid, self.records)
