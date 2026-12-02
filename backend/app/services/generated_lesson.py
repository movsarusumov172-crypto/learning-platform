import logging
import re

from pydantic import TypeAdapter, ValidationError

from app.models.lesson import PublicBlock, WidgetBlock
from app.services.lesson_engine import PrivateAssessment

BLOCKS = TypeAdapter(list[PublicBlock])
ASSESSMENTS = TypeAdapter(list[PrivateAssessment])
WIDGET = TypeAdapter(WidgetBlock)
MAX_WIDGETS_PER_LESSON = 1
# Shorter answer texts ("Да", "int", "5") also appear in honest widgets, so they are not matched.
MIN_REVEALING_TEXT_LENGTH = 8
ANSWER_PHRASE = re.compile(r"правильн\w*\s+ответ|correct\s+answer", re.IGNORECASE)

logger = logging.getLogger(__name__)


def validate_generated_lesson(blocks: object, assessments: object) -> tuple[list[PublicBlock], list[PrivateAssessment]]:
    """Validate public blocks and private criteria before saving a generated lesson.

    A widget is optional decoration, so an invalid one is dropped instead of failing the lesson.
    """
    if not isinstance(blocks, list):
        raise ValueError("Generated blocks must be a list")
    widget_positions = [index for index, block in enumerate(blocks) if _is_widget(block)]
    public = BLOCKS.validate_python([
        block for index, block in enumerate(blocks) if index not in widget_positions
    ])
    exercise_ids = {block.id for block in public}
    widget_ids = {
        widget_id for index in widget_positions
        if isinstance(widget_id := blocks[index].get("id"), str) and widget_id not in exercise_ids
    }
    # A widget is not an exercise; a model "assessment" for it is dropped together with it.
    private = [
        record for record in ASSESSMENTS.validate_python(assessments)
        if record.block_id not in widget_ids
    ]
    for block in public:
        if not block.id.strip():
            raise ValueError("Block IDs must not be empty")
        if block.type == "theory" and not block.content.body.strip():
            raise ValueError("Theory must not be empty")
        if block.type == "code" and (not block.content.language.strip() or not block.content.code.strip()):
            raise ValueError("Code and its language must not be empty")
        if block.type in {"multiple_choice", "text_input", "practice"} and not block.content.prompt.strip():
            raise ValueError("Exercise prompts must not be empty")
        if block.type == "multiple_choice":
            options = block.content.options
            if len(options) < 2 or any(not option.id.strip() or not option.text.strip() for option in options):
                raise ValueError("Choice exercises require at least two nonempty options")
            normalized = [" ".join(option.text.split()).casefold() for option in options]
            if len(set(normalized)) != len(normalized):
                raise ValueError("Choice option text must be unique")
    block_ids = [block.id for block in public]
    if len(set(block_ids)) != len(block_ids):
        raise ValueError("Block IDs must be unique")
    if not any(block.type == "theory" for block in public):
        raise ValueError("A generated lesson requires theory")
    exercises = {block.id: block for block in public if block.type in {"multiple_choice", "text_input", "practice"}}
    if not 3 <= len(exercises) <= 5:
        raise ValueError("A generated lesson requires three to five exercises")
    if len(private) != len(exercises) or {record.block_id for record in private} != exercises.keys():
        raise ValueError("Private assessments must match all exercise IDs exactly once")
    for record in private:
        block = exercises[record.block_id]
        if block.type == "multiple_choice":
            if record.evaluation_mode != "choice" or record.criteria.get("expected") not in {
                option.id for option in block.content.options
            }:
                raise ValueError("Choice assessment must reference a valid option")
        elif record.evaluation_mode != "semantic" or not isinstance(record.criteria.get("rubric"), str) or not record.criteria["rubric"].strip():
            raise ValueError("Open exercise requires an evaluation rubric")
    return _insert_safe_widgets(blocks, widget_positions, public, private), private


def _is_widget(block: object) -> bool:
    return isinstance(block, dict) and block.get("type") == "widget"


def _insert_safe_widgets(
    raw_blocks: list[object],
    widget_positions: list[int],
    public: list[PublicBlock],
    private: list[PrivateAssessment],
) -> list[PublicBlock]:
    """Put back at most one valid widget at its original position."""
    revealing_texts = _revealing_texts(public, private)
    used_ids = {block.id for block in public}
    accepted: dict[int, WidgetBlock] = {}
    for position in widget_positions:
        widget = _accept_widget(raw_blocks[position], used_ids, revealing_texts)
        if widget is None:
            continue
        if len(accepted) == MAX_WIDGETS_PER_LESSON:
            logger.warning("Dropped an extra generated widget")
            continue
        accepted[position] = widget
        used_ids.add(widget.id)
    if not accepted:
        return public
    result: list[PublicBlock] = []
    remaining = iter(public)
    for position in range(len(raw_blocks)):
        if position in accepted:
            result.append(accepted[position])
        elif position not in widget_positions:
            result.append(next(remaining))
    return result


def _accept_widget(
    raw_block: object, used_ids: set[str], revealing_texts: list[str]
) -> WidgetBlock | None:
    # Log only fixed reasons: the markup and even the model-chosen ID may contain an answer.
    try:
        widget = WIDGET.validate_python(raw_block)
    except ValidationError as error:
        logger.warning(
            "Dropped invalid generated widget: %d validation errors", error.error_count()
        )
        return None
    if widget.id in used_ids:
        logger.warning("Dropped a generated widget: its ID is already used")
        return None
    if _reveals_answer(widget, revealing_texts):
        logger.warning("Dropped a generated widget: it may reveal an answer")
        return None
    return widget


def _revealing_texts(public: list[PublicBlock], private: list[PrivateAssessment]) -> list[str]:
    """Collect correct option texts and rubrics that must not appear in a widget."""
    blocks = {block.id: block for block in public}
    texts: list[str] = []
    for record in private:
        block = blocks[record.block_id]
        if block.type == "multiple_choice":
            expected = record.criteria["expected"]
            texts += [option.text for option in block.content.options if option.id == expected]
        else:
            texts.append(record.criteria["rubric"])
    normalized = (_normalize(text) for text in texts)
    return [text for text in normalized if len(text) >= MIN_REVEALING_TEXT_LENGTH]


def _reveals_answer(widget: WidgetBlock, revealing_texts: list[str]) -> bool:
    content = widget.content
    visible = _normalize(" ".join((content.title, content.description, content.html)))
    if ANSWER_PHRASE.search(visible):
        return True
    return any(text in visible for text in revealing_texts)


def _normalize(text: str) -> str:
    return " ".join(text.casefold().split())
