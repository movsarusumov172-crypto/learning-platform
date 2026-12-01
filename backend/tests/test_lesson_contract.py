from unittest import TestCase

from pydantic import ValidationError

from app.models.lesson import PublicLesson
from app.models.submission import validate_submission


class LessonContractTests(TestCase):
    def setUp(self) -> None:
        self.payload = {
            "contract_version": "1.0",
            "id": "lesson-1",
            "path_id": "path-1",
            "title": "Variables",
            "status": "in_progress",
            "blocks": [
                {
                    "id": "block-z",
                    "type": "theory",
                    "content": {"format": "markdown", "body": "Name a value."},
                },
                {
                    "id": "block-a",
                    "type": "multiple_choice",
                    "content": {"prompt": "Pick a name", "options": [{"id": "a", "text": "x"}]},
                },
                {"id": "block-text", "type": "text_input", "content": {"prompt": "Explain."}},
            ],
        }

    def test_public_payload_preserves_block_order_and_omits_absent_fields(self) -> None:
        lesson = PublicLesson.model_validate(self.payload)
        self.assertEqual(lesson.to_public_payload(), self.payload)

    def test_public_model_rejects_private_choice_fields(self) -> None:
        choice = self.payload["blocks"][1]["content"]
        choice["correct_option_id"] = "a"
        with self.assertRaises(ValidationError) as error:
            PublicLesson.model_validate(self.payload)
        self.assertEqual(error.exception.errors()[0]["type"], "extra_forbidden")

    def test_submission_checks_the_lesson_blocks_and_choice_options(self) -> None:
        lesson = PublicLesson.model_validate(self.payload)
        choice_answer = {"block_id": "block-a", "value": {"option_id": "a"}}
        text_answer = {"block_id": "block-text", "value": {"text": "A name for a value."}}
        valid = {"answers": [choice_answer, text_answer]}
        self.assertEqual(validate_submission(lesson, valid).model_dump(), valid)

        invalid_answers = {
            "unknown block ID": [{**choice_answer, "block_id": "other-lesson"}],
            "informational blocks": [{**text_answer, "block_id": "block-z"}],
            "unknown option ID": [{**choice_answer, "value": {"option_id": "missing"}}],
            "requires option_id": [{**text_answer, "block_id": "block-a"}],
            "require text": [{**choice_answer, "block_id": "block-text"}],
            "is repeated": [choice_answer, choice_answer],
        }
        for expected_error, answers in invalid_answers.items():
            with self.subTest(expected_error=expected_error), self.assertRaisesRegex(
                ValueError, expected_error
            ):
                validate_submission(lesson, {"answers": answers})
