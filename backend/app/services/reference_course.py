from pydantic import TypeAdapter

from app.models.lesson import PublicBlock
from app.models.submission import ChoiceValue, TextValue
from app.services.lesson_engine import AssessmentUnavailable, EvaluationResult, LessonContext, PrivateAssessment

DIRECTION_ID = "programming"
SPECIALIZATION_ID = "python"
COURSE_TITLE = "Основы Python"
COURSE_TOPIC = "Python"
STAGE_TITLE = "Первые программы"
LESSONS = (("variables", "Переменные"), ("output", "Вывод на экран"))

BLOCKS = {
    "variables": [
        {"id": "theory", "type": "theory", "content": {
            "format": "markdown", "body": "Переменная связывает имя со значением. Знак `=` выполняет присваивание.",
        }},
        {"id": "example", "type": "code", "content": {"language": "python", "code": "score = 7"}},
        {"id": "valid-name", "type": "multiple_choice", "content": {
            "prompt": "Какое имя переменной допустимо в Python?",
            "options": [
                {"id": "a", "text": "2score"},
                {"id": "b", "text": "my_score"},
                {"id": "c", "text": "my-score"},
            ],
        }},
        {"id": "example-name", "type": "text_input", "content": {
            "prompt": "Введите имя переменной из примера без кавычек.",
        }},
        {"id": "assignment", "type": "practice", "content": {
            "prompt": "Одной строкой присвойте переменной points целое число 7.", "language": "python",
        }},
    ],
    "output": [
        {"id": "theory", "type": "theory", "content": {
            "format": "markdown", "body": "Функция `print` выводит переданное ей значение на экран.",
        }},
        {"id": "example", "type": "code", "content": {"language": "python", "code": "print(2 + 3)"}},
        {"id": "output-value", "type": "text_input", "content": {
            "prompt": "Какое число будет выведено в примере? Введите только число.",
        }},
    ],
}

ASSESSMENTS = {
    "variables": (
        ("valid-name", "choice", "b", "Имя может содержать буквы, цифры и подчёркивания. С цифры начинать нельзя."),
        ("example-name", "text", "score", "Имя переменной находится слева от знака присваивания."),
        ("assignment", "assignment", "points=7", "Поставьте имя слева, а числовое значение без кавычек справа."),
    ),
    "output": (("output-value", "text", "5", "Сначала вычислите выражение внутри скобок."),),
}

BLOCK_LIST = TypeAdapter(list[PublicBlock])


class ReferenceCourse:
    """Curated Backend content with deterministic grading for the reference course."""

    lessons = LESSONS

    def generate_lesson(self, context: LessonContext) -> tuple[list[PublicBlock], list[PrivateAssessment]]:
        blocks = BLOCK_LIST.validate_python(BLOCKS[context.lesson_key])
        assessments = [
            PrivateAssessment(block_id=block_id, evaluation_mode=mode, criteria={"expected": expected, "hint": hint})
            for block_id, mode, expected, hint in ASSESSMENTS[context.lesson_key]
        ]
        return blocks, assessments

    def evaluate_answer(
        self,
        block: PublicBlock,
        answer: ChoiceValue | TextValue,
        private_assessment: PrivateAssessment,
    ) -> EvaluationResult:
        if private_assessment.evaluation_mode == "semantic":
            raise AssessmentUnavailable("AI Engine is required for this lesson")
        expected = private_assessment.criteria["expected"]
        if block.type == "multiple_choice" and isinstance(answer, ChoiceValue):
            is_correct = answer.option_id == expected
        elif isinstance(answer, TextValue) and private_assessment.evaluation_mode == "assignment":
            source = answer.text.strip()
            left, separator, right = source.partition("=")
            is_correct = len(source.splitlines()) == 1 and f"{left.strip()}{separator}{right.strip()}" == expected
        else:
            is_correct = isinstance(answer, TextValue) and answer.text.strip() == expected
        return EvaluationResult(
            is_correct=is_correct,
            feedback="Верно." if is_correct else "Пока неверно.",
            hint=None if is_correct else str(private_assessment.criteria.get("hint", "Перечитайте условие и попробуйте ещё раз.")),
        )
