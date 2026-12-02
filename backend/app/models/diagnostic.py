from typing import Literal

from pydantic import field_validator

from app.models import ContractModel
from app.models.lesson import PublicLesson
from app.models.submission import ChoiceValue, TextValue, validate_submission


class UnknownValue(ContractModel):
    unknown: Literal[True]

    @field_validator("unknown", mode="before")
    @classmethod
    def require_true_boolean(cls, value: object) -> object:
        if value is not True:
            raise ValueError("An unknown answer requires the boolean true")
        return value


class DiagnosticAnswer(ContractModel):
    block_id: str
    value: ChoiceValue | TextValue | UnknownValue


class DiagnosticSubmission(ContractModel):
    answers: list[DiagnosticAnswer]


class DiagnosticChoice(ContractModel):
    level: Literal["normal", "easy", "beginner", "stay"]


class DiagnosticLevelChange(DiagnosticChoice):
    path_id: str
    lesson_id: str


def validate_diagnostic_submission(
    lesson: PublicLesson, payload: object
) -> DiagnosticSubmission:
    submission = DiagnosticSubmission.model_validate(payload)
    blocks = {block.id: block for block in lesson.blocks}
    seen: set[str] = set()
    for answer in submission.answers:
        block = blocks.get(answer.block_id)
        if answer.block_id in seen or block is None:
            raise ValueError("Unknown or duplicate diagnostic block")
        seen.add(answer.block_id)
        if block.type not in {"practice", "text_input", "multiple_choice"}:
            raise ValueError("Diagnostic answers require interactive blocks")
        if isinstance(answer.value, UnknownValue):
            continue
        validate_submission(lesson, {"answers": [answer.model_dump()]})
    return submission
