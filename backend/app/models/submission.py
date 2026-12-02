from typing import Literal
from pydantic import Field

from app.models import ContractModel
from app.models.learning import Progress
from app.models.lesson import (
    MultipleChoiceBlock,
    PracticeBlock,
    PublicLesson,
    TextInputBlock,
)


class ChoiceValue(ContractModel):
    option_id: str


class TextValue(ContractModel):
    text: str


class Answer(ContractModel):
    block_id: str
    value: ChoiceValue | TextValue


class Submission(ContractModel):
    answers: list[Answer]
    request_id: str | None = Field(default=None, min_length=1, max_length=100, exclude_if=lambda value: value is None)


class Score(ContractModel):
    value: int
    maximum: int


class BlockResult(ContractModel):
    block_id: str
    is_correct: bool
    feedback: str
    hint: str | None


class SubmissionResult(ContractModel):
    lesson_id: str
    status: Literal["submitted", "completed"]
    score: Score
    feedback: str
    results: list[BlockResult]
    progress: Progress


def validate_submission(lesson: PublicLesson, payload: object) -> Submission:
    """Validate the answers against the exact lesson revision being answered."""
    submission = Submission.model_validate(payload)
    blocks_by_id = {block.id: block for block in lesson.blocks}
    answered_ids: set[str] = set()

    for answer in submission.answers:
        if answer.block_id in answered_ids:
            raise ValueError("block ID is repeated in the submission")
        answered_ids.add(answer.block_id)

        block = blocks_by_id.get(answer.block_id)
        if block is None:
            raise ValueError("answer references an unknown block ID")

        value = answer.value
        if isinstance(block, MultipleChoiceBlock):
            if not isinstance(value, ChoiceValue):
                raise ValueError("multiple_choice requires option_id")
            if not any(option.id == value.option_id for option in block.content.options):
                raise ValueError("answer references an unknown option ID")
        elif isinstance(block, (TextInputBlock, PracticeBlock)):
            if not isinstance(value, TextValue):
                raise ValueError("text_input and practice require text")
        else:
            raise ValueError("informational blocks do not accept answers")

    return submission
