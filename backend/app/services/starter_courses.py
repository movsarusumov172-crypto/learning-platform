"""Select authored programs by learner level and diagnostics by difficulty."""

from dataclasses import dataclass

from app.ai_engine.catalog import (
    load_diagnostic,
    load_diagnostic_assessments,
    load_lesson_assessments,
    load_lessons,
    load_program,
)
from app.models.lesson import PublicBlock
from app.services.directions import starter_direction_for_topic
from app.services.generated_lesson import validate_generated_lesson
from app.services.lesson_engine import PrivateAssessment


@dataclass(frozen=True)
class StarterLesson:
    title: str
    objective: str
    blocks: list[PublicBlock]
    assessments: list[PrivateAssessment]


@dataclass(frozen=True)
class StarterStage:
    title: str
    lessons: list[StarterLesson]


@dataclass(frozen=True)
class StarterProgram:
    title: str
    stages: list[StarterStage]


def starter_program(direction_id: str, current_level: str) -> StarterProgram:
    program = load_program(direction_id, current_level)
    lessons = {lesson.id: lesson for lesson in load_lessons(direction_id, current_level)}
    records = load_lesson_assessments(direction_id, current_level)
    stages = []
    for stage in program.stages:
        prepared = []
        for lesson in stage.lessons:
            blocks, assessments = validate_generated_lesson(
                [block.model_dump(exclude_none=True) for block in lessons[lesson.id].blocks],
                [record.model_dump() for record in records[lesson.id]],
            )
            prepared.append(StarterLesson(lesson.title, lesson.objective, blocks, assessments))
        stages.append(StarterStage(stage.title, prepared))
    return StarterProgram(program.title, stages)


def starter_diagnostic(
    topic: str, *, current_level: str, difficulty: str, lesson_number: int
) -> dict[str, object] | None:
    direction_id = starter_direction_for_topic(topic)
    if direction_id is None:
        return None
    lesson = load_diagnostic(
        direction_id, current_level, difficulty=difficulty, variant=lesson_number
    )
    records = load_diagnostic_assessments(
        direction_id, current_level, difficulty=difficulty, variant=lesson_number
    )
    return {
        "blocks": [block.model_dump(exclude_none=True) for block in lesson.blocks],
        "assessments": [record.model_dump() for record in records],
    }
