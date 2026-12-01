"""Server-side access to the replacement catalog; does not change stored courses."""

import json
from pathlib import Path
from typing import Literal

from pydantic import Field, TypeAdapter, model_validator

from app.ai_engine.engine import validate_public_blocks_json
from app.models import ContractModel
from app.models.lesson import PublicLesson
from app.services.lesson_engine import PrivateAssessment

CATALOG_ROOT = Path(__file__).with_name("catalog_data")
DIRECTIONS = ("programming", "english", "neural-networks", "exam-preparation")
LEVELS = ("beginner", "intermediate", "advanced")
DIFFICULTIES = ("easy", "normal", "hard")
LESSON_COUNT = 10
DIAGNOSTIC_VARIANTS = 3
QUESTIONS_PER_DIAGNOSTIC = 7
ANSWERABLE = {"multiple_choice", "text_input", "practice"}


class ProgramLesson(ContractModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    objective: str = Field(min_length=1)


class ProgramStage(ContractModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    lessons: list[ProgramLesson] = Field(min_length=2, max_length=2)


class CatalogProgram(ContractModel):
    catalog_version: Literal["2026-12-02"]
    contract_version: Literal["1.0"]
    direction_id: Literal["programming", "english", "neural-networks", "exam-preparation"]
    current_level: Literal["beginner", "intermediate", "advanced"]
    title: str = Field(min_length=1)
    prerequisites: str = Field(min_length=1)
    phases: list[str] = Field(min_length=5, max_length=5)
    stages: list[ProgramStage] = Field(min_length=5, max_length=5)

    @model_validator(mode="after")
    def check_identifiers(self) -> "CatalogProgram":
        stage_ids = [stage.id for stage in self.stages]
        lesson_ids = [lesson.id for stage in self.stages for lesson in stage.lessons]
        if len(set(stage_ids)) != len(stage_ids) or len(set(lesson_ids)) != LESSON_COUNT:
            raise ValueError("Catalog stage and lesson identifiers must be unique")
        return self


class DiagnosticAssessment(ContractModel):
    block_id: str = Field(min_length=1)
    criteria: str = Field(min_length=1)
    correct_option_id: None


LESSONS = TypeAdapter(list[PublicLesson])
ASSESSMENTS = TypeAdapter(dict[str, list[PrivateAssessment]])
DIAGNOSTICS = TypeAdapter(dict[str, list[PublicLesson]])
DIAGNOSTIC_ASSESSMENTS = TypeAdapter(dict[str, list[list[DiagnosticAssessment]]])


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"Duplicate JSON key: {key}")
        value[key] = item
    return value


def _read(directory: Path, filename: str) -> object:
    # Duplicate keys must fail rather than silently replace authored content.
    return json.loads(
        (directory / filename).read_text(encoding="utf-8"), object_pairs_hook=_unique_object
    )


def _directory(direction: str, current_level: str) -> Path:
    if direction not in DIRECTIONS or current_level not in LEVELS:
        raise ValueError("Unknown catalog direction or current level")
    return CATALOG_ROOT / direction / current_level


def load_program(direction: str, current_level: str) -> CatalogProgram:
    program = CatalogProgram.model_validate(
        _read(_directory(direction, current_level), "program.json")
    )
    if (program.direction_id, program.current_level) != (direction, current_level):
        raise ValueError("Program metadata does not match its catalog directory")
    return program


def _checked_lesson(lesson: PublicLesson) -> PublicLesson:
    validate_public_blocks_json(json.dumps(
        [block.model_dump(exclude_none=True) for block in lesson.blocks], ensure_ascii=False
    ))
    return lesson


def load_lessons(direction: str, current_level: str) -> list[PublicLesson]:
    lessons = LESSONS.validate_python(
        _read(_directory(direction, current_level), "lessons.public.json")
    )
    program = load_program(direction, current_level)
    expected = [lesson.id for stage in program.stages for lesson in stage.lessons]
    if [lesson.id for lesson in lessons] != expected:
        raise ValueError("Public lessons must match the ordered program")
    return [_checked_lesson(lesson) for lesson in lessons]


def load_lesson_assessments(
    direction: str, current_level: str
) -> dict[str, list[PrivateAssessment]]:
    """Private data: never include this result in an HTTP lesson response."""
    return ASSESSMENTS.validate_python(
        _read(_directory(direction, current_level), "lessons.private.json")
    )


def _diagnostic_index(difficulty: str, variant: int) -> int:
    if difficulty not in DIFFICULTIES:
        raise ValueError("Unknown diagnostic difficulty")
    if type(variant) is not int or not 1 <= variant <= DIAGNOSTIC_VARIANTS:
        raise ValueError("Diagnostic variant must be an integer from 1 to 3")
    return variant - 1


def load_diagnostic(
    direction: str, current_level: str, *, difficulty: str, variant: int
) -> PublicLesson:
    index = _diagnostic_index(difficulty, variant)
    tests = DIAGNOSTICS.validate_python(
        _read(_directory(direction, current_level), "diagnostics.public.json")
    )
    if set(tests) != set(DIFFICULTIES) or len(tests[difficulty]) != DIAGNOSTIC_VARIANTS:
        raise ValueError("Expected three diagnostic variants for every difficulty")
    lesson = _checked_lesson(tests[difficulty][index])
    if len(lesson.blocks) != QUESTIONS_PER_DIAGNOSTIC:
        raise ValueError("A diagnostic must have exactly seven questions")
    return lesson


def load_diagnostic_assessments(
    direction: str, current_level: str, *, difficulty: str, variant: int
) -> list[DiagnosticAssessment]:
    """Private data for the existing semantic diagnostic grader."""
    index = _diagnostic_index(difficulty, variant)
    records = DIAGNOSTIC_ASSESSMENTS.validate_python(
        _read(_directory(direction, current_level), "diagnostics.private.json")
    )
    if set(records) != set(DIFFICULTIES) or len(records[difficulty]) != DIAGNOSTIC_VARIANTS:
        raise ValueError("Expected private criteria for all diagnostic variants")
    return records[difficulty][index]


def validate_catalog() -> tuple[int, int, int]:
    """Validate the authored release. Return program, lesson and diagnostic counts."""
    program_count = lesson_count = diagnostic_count = 0
    for direction in DIRECTIONS:
        for current_level in LEVELS:
            lessons = load_lessons(direction, current_level)
            private = load_lesson_assessments(direction, current_level)
            if set(private) != {lesson.id for lesson in lessons}:
                raise ValueError("Private lesson IDs must exactly match public lesson IDs")
            for lesson in lessons:
                _check_assessments(lesson, private[lesson.id])
            for difficulty in DIFFICULTIES:
                _validate_difficulty(direction, current_level, difficulty)
            program_count += 1
            lesson_count += len(lessons)
            diagnostic_count += len(DIFFICULTIES) * DIAGNOSTIC_VARIANTS
    return program_count, lesson_count, diagnostic_count


def _check_assessments(lesson: PublicLesson, records: list[PrivateAssessment]) -> None:
    expected = {block.id for block in lesson.blocks if block.type in ANSWERABLE}
    if len(records) != len(expected) or {record.block_id for record in records} != expected:
        raise ValueError("Every answerable lesson block must have exactly one private rubric")
    for record in records:
        rubric = record.criteria.get("rubric")
        if (
            record.evaluation_mode != "semantic"
            or set(record.criteria) != {"rubric"}
            or not isinstance(rubric, str)
            or not rubric.strip()
        ):
            raise ValueError("Open catalog exercises require a nonempty semantic rubric")


def _validate_difficulty(direction: str, current_level: str, difficulty: str) -> None:
    seen: set[str] = set()
    for variant in range(1, DIAGNOSTIC_VARIANTS + 1):
        lesson = load_diagnostic(direction, current_level, difficulty=difficulty, variant=variant)
        records = load_diagnostic_assessments(
            direction, current_level, difficulty=difficulty, variant=variant
        )
        expected = {block.id for block in lesson.blocks}
        if len(records) != len(expected) or {record.block_id for record in records} != expected:
            raise ValueError("Diagnostic rubrics must match every question exactly once")
        for block in lesson.blocks:
            required_type = "text_input" if difficulty == "easy" else "practice"
            if block.type != required_type:
                raise ValueError("Normal and hard diagnostics must require written solutions")
            prompt = block.content.prompt.strip().casefold()
            if prompt in seen:
                raise ValueError("Diagnostic variants must not repeat question prompts")
            seen.add(prompt)


if __name__ == "__main__":
    print("Programs, lessons, diagnostics:", validate_catalog())
