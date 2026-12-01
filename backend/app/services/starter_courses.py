"""Locally authored starter courses with deterministic choice assessment."""

from dataclasses import dataclass

from app.models.lesson import PublicBlock
from app.services.course_content.languages import ENGLISH, PYTHON
from app.services.course_content.study import EXAM_PREPARATION, NEURAL_NETWORKS
from app.services.lesson_engine import LessonContext, PrivateAssessment
from app.services.reference_course import BLOCK_LIST, ReferenceCourse


@dataclass(frozen=True)
class StarterLesson:
    title: str
    blocks: list[PublicBlock]
    assessments: list[PrivateAssessment]


def starter_lessons(direction_id: str) -> list[StarterLesson]:
    courses = {
        "programming": PYTHON,
        "english": ENGLISH,
        "neural-networks": NEURAL_NETWORKS,
        "exam-preparation": EXAM_PREPARATION,
    }
    lessons = []
    if direction_id == "programming":
        reference = ReferenceCourse()
        for lesson_key, title in reference.lessons:
            blocks, assessments = reference.generate_lesson(
                LessonContext(lesson_key, "Python", "beginner", "Основы Python")
            )
            lessons.append(StarterLesson(title, blocks, assessments))
        content = courses[direction_id][2:]
    else:
        content = courses[direction_id]

    for lesson_number, (title, theory, questions) in enumerate(content):
        blocks = [{
            "id": "theory", "type": "theory",
            "content": {"format": "markdown", "body": theory},
        }]
        assessments = []
        for question_number, (prompt, correct, wrong_one, wrong_two) in enumerate(questions):
            options = [correct, wrong_one, wrong_two]
            offset = (lesson_number + question_number) % len(options)
            options = options[offset:] + options[:offset]
            block_id = f"question-{question_number + 1}"
            blocks.append({
                "id": block_id, "type": "multiple_choice",
                "content": {
                    "prompt": prompt,
                    "options": [
                        {"id": f"option-{index + 1}", "text": option}
                        for index, option in enumerate(options)
                    ],
                },
            })
            assessments.append(PrivateAssessment(
                block_id=block_id, evaluation_mode="choice",
                criteria={
                    "expected": f"option-{options.index(correct) + 1}",
                    "hint": "Перечитайте объяснение и попробуйте ещё раз.",
                },
            ))
        lessons.append(StarterLesson(title, BLOCK_LIST.validate_python(blocks), assessments))
    return lessons


def starter_diagnostic(topic: str, lesson_number: int) -> dict | None:
    directions = {
        "Python": "programming",
        "Английский язык": "english",
        "Работа с нейросетями": "neural-networks",
        "Подготовка к экзамену": "exam-preparation",
    }
    direction_id = directions.get(topic)
    if direction_id is None:
        return None
    questions = []
    for lesson in starter_lessons(direction_id):
        assessments = {record.block_id: record for record in lesson.assessments}
        for block in lesson.blocks:
            if block.type == "multiple_choice":
                questions.append((block, assessments[block.id]))
    first = (lesson_number - 1) * 7
    selected = questions[first:first + 7]
    if len(selected) != 7:
        raise ValueError("Not enough questions for a starter diagnostic")
    blocks = []
    records = []
    for index, (block, assessment) in enumerate(selected):
        block_id = f"question-{index + 1}"
        public = block.model_dump(exclude_none=True)
        public["id"] = block_id
        blocks.append(public)
        records.append({
            "block_id": block_id,
            "criteria": "",
            "correct_option_id": assessment.criteria["expected"],
        })
    return {"blocks": blocks, "assessments": records}
