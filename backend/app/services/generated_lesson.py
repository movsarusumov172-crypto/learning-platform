from pydantic import TypeAdapter

from app.models.lesson import PublicBlock
from app.services.lesson_engine import PrivateAssessment

BLOCKS = TypeAdapter(list[PublicBlock])
ASSESSMENTS = TypeAdapter(list[PrivateAssessment])


def validate_generated_lesson(blocks: object, assessments: object) -> tuple[list[PublicBlock], list[PrivateAssessment]]:
    """Validate public blocks and private criteria before saving a generated lesson."""
    public = BLOCKS.validate_python(blocks)
    private = ASSESSMENTS.validate_python(assessments)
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
    return public, private
