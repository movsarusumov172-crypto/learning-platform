from dataclasses import dataclass
from typing import Protocol

from pydantic import JsonValue

from app.models import ContractModel
from app.models.learning import Level
from app.models.lesson import PublicBlock
from app.models.submission import ChoiceValue, TextValue


@dataclass(frozen=True)
class LessonContext:
    lesson_key: str
    topic: str
    current_level: Level
    learning_goal: str


class PrivateAssessment(ContractModel):
    block_id: str
    evaluation_mode: str
    criteria: dict[str, JsonValue]


class EvaluationResult(ContractModel):
    is_correct: bool
    feedback: str
    hint: str | None


class AssessmentUnavailable(RuntimeError):
    """The grader could not produce a result for the submission."""


class AssessmentInputError(ValueError):
    """The grader cannot accept the submitted text."""


class LessonEngine(Protocol):
    """Backend boundary based on the conceptual Content Contract v1.0 interface."""

    @property
    def lessons(self) -> tuple[tuple[str, str], ...]:
        ...

    def generate_lesson(self, context: LessonContext) -> tuple[list[PublicBlock], list[PrivateAssessment]]:
        ...

    def evaluate_answer(
        self,
        block: PublicBlock,
        answer: ChoiceValue | TextValue,
        private_assessment: PrivateAssessment,
    ) -> EvaluationResult:
        ...
