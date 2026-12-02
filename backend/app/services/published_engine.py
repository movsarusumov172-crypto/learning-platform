import asyncio
import logging
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from threading import BoundedSemaphore
from types import ModuleType

from pydantic import ValidationError

from app.config import BACKEND_DIR
from app.models.lesson import PublicBlock
from app.models.submission import ChoiceValue, TextValue
from app.services.lesson_engine import (
    AssessmentInputError,
    AssessmentUnavailable,
    EvaluationResult,
    LessonContext,
    PrivateAssessment,
)
from app.services.errors import ApiError
from app.services.generated_lesson import validate_generated_lesson
from app.services.reference_course import BLOCK_LIST, ReferenceCourse
from app.services.provider_limits import RateLimitedProvider

logger = logging.getLogger(__name__)

# A full lesson (up to 4096 output tokens) usually takes 15-35 s; in a check on the production
# server 2 of 4 lessons hit the provider's 30-second default and had to be regenerated.
# Grading and the mentor keep the short default so that a stuck provider fails them quickly.
GENERATION_TIMEOUT_SECONDS = 90
# Background generation has its own slots: a 20-40 s lesson must never take the slots that
# grading and the mentor need to answer a learner now. The per-minute request limit still applies.
GENERATION_SLOTS = 2
GENERATION_SLOT_WAIT_SECONDS = 60
# Reasons are logged, not shown to users; long ones may quote model output.
MAX_LOGGED_REASON_LENGTH = 300

INTRO_KEY = "programming-intro"
# Backend records for the published first lesson's IDs. These never enter the public block list.
INTRO_ASSESSMENTS = (
    ("intro-output-choice", "choice", {
        "expected": "a", "hint": "Проследи команды сверху вниз, по одной строке за раз.",
    }),
    ("intro-order-choice", "choice", {
        "expected": "b", "hint": "Обрати внимание на порядок вызовов.",
    }),
    ("intro-explain", "semantic", {
        "rubric": "Ответ объясняет, что команда выводит текст «Привет!». Допустимы равнозначные формулировки.",
        "hint": "Подумай, что появляется на экране после команды.",
    }),
    ("intro-practice", "semantic", {
        "rubric": "Две корректные команды Python выводят Привет и Python по порядку, на разных строках. "
                  "Допустимы одинарные и двойные кавычки, пробелы и завершающая пустая строка.",
        "hint": "Для каждой строки вывода нужна своя команда.",
    }),
)


def failure_reason(error: BaseException) -> str:
    """Describe an AI failure for the server log without generated text or credentials.

    Engine and Backend checks raise short fixed messages ("Provider returned HTTP 429",
    "Lesson requires theory"). Pydantic validation errors quote the generated text,
    so for them only the number of failed checks is logged.
    """
    if isinstance(error, ValidationError):
        return f"generated data failed {error.error_count()} schema checks"
    reason = f"{type(error).__name__}: {error}"
    if error.__cause__ is not None:
        reason += f" <- {failure_reason(error.__cause__)}"
    return reason[:MAX_LOGGED_REASON_LENGTH]


def find_engine_dir() -> Path:
    colocated = BACKEND_DIR / "app" / "ai_engine"
    if (colocated / "engine.py").is_file():
        return colocated
    repository = BACKEND_DIR.parent
    return repository.with_name(f"{repository.name}-ai-engine") / "backend" / "app" / "ai_engine"


def load_published_module(engine_dir: Path) -> ModuleType:
    source = engine_dir / "engine.py"
    if not source.is_file():
        raise RuntimeError("AI Engine source is missing; set LEARNING_AI_ENGINE_DIR to the published engine directory")
    spec = spec_from_file_location("_published_learning_ai_engine", source)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load the published AI Engine module")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PublishedEngineCourse(ReferenceCourse):
    lessons = ((INTRO_KEY, "Основы программирования"), *ReferenceCourse.lessons)

    def __init__(
        self, module: ModuleType, provider: object, lesson_file: Path,
        generation_provider: object | None = None,
    ) -> None:
        self.module = module
        self.provider = RateLimitedProvider(provider, module.ProviderError)
        self.generation_provider = self.provider.sharing_limit(generation_provider or provider)
        self._slots = BoundedSemaphore(2)
        self._generation_slots = BoundedSemaphore(GENERATION_SLOTS)
        try:
            self._intro_blocks = module.validate_public_blocks_json(lesson_file.read_text(encoding="utf-8"))
            self.generate_lesson(LessonContext(INTRO_KEY, "Python", "beginner", ""))
        except (OSError, ValueError):
            raise RuntimeError("The published AI Engine lesson and Backend assessment records do not match") from None

    @classmethod
    def from_environment(cls, engine_dir: Path | None) -> "PublishedEngineCourse":
        source = engine_dir if engine_dir is not None else find_engine_dir()
        module = load_published_module(source)
        try:
            provider = module.TookenProvider.from_environment()
            generation_provider = module.TookenProvider.from_environment(
                timeout=GENERATION_TIMEOUT_SECONDS,
            )
        except ValueError:
            raise RuntimeError("AI requires LEARNING_LLM_PROVIDER configuration: tooken uses TOOKEN_API_KEY; vsellm uses VSELLM_API_KEY.") from None
        return cls(
            module, provider, source / "python_first_lesson.blocks.json", generation_provider,
        )

    def generate_course_draft(self, *, topic: str, goal: str, level: str) -> object:
        if not self._generation_slots.acquire(timeout=GENERATION_SLOT_WAIT_SECONDS):
            logger.warning("AI course outline skipped: all generation slots stayed busy")
            raise ApiError(503, "generation_unavailable", "Course generation is temporarily unavailable.")
        try:
            return asyncio.run(self.module.generate_course(
                self.generation_provider, topic=topic, goal=goal, level=level,
            ))
        except (self.module.ProviderError, ValueError) as error:
            logger.warning("AI course outline failed: %s", failure_reason(error))
            raise ApiError(
                503, "generation_unavailable", "Course generation is temporarily unavailable.",
            ) from None
        finally:
            self._generation_slots.release()

    def generate_content(self, **context: str) -> tuple[list[PublicBlock], list[PrivateAssessment]]:
        if not self._generation_slots.acquire(timeout=GENERATION_SLOT_WAIT_SECONDS):
            logger.warning("AI lesson skipped: all generation slots stayed busy")
            raise ApiError(503, "generation_unavailable", "Course generation is temporarily unavailable.")
        try:
            return asyncio.run(self._generate_valid_content(**context))
        except (self.module.ProviderError, ValueError, TypeError, KeyError) as error:
            logger.warning("AI lesson failed: %s", failure_reason(error))
            raise ApiError(
                503, "generation_unavailable", "Course generation is temporarily unavailable.",
            ) from None
        finally:
            self._generation_slots.release()

    async def _generate_valid_content(self, **context: str) -> tuple[list[PublicBlock], list[PrivateAssessment]]:
        # Retry invalid content once; provider failures are propagated without retry.
        for attempt in range(2):
            result = await self.module.generate_lesson(self.generation_provider, **context)
            try:
                if not isinstance(result, dict) or set(result) != {"blocks", "assessments"}:
                    raise ValueError("Invalid generated lesson")
                return validate_generated_lesson(result["blocks"], result["assessments"])
            except (ValueError, TypeError, KeyError):
                if attempt == 1:
                    raise
        raise AssertionError("unreachable")

    def generate_lesson(self, context: LessonContext) -> tuple[list[PublicBlock], list[PrivateAssessment]]:
        if context.lesson_key != INTRO_KEY:
            return super().generate_lesson(context)
        blocks = BLOCK_LIST.validate_python(self._intro_blocks)
        records = [
            PrivateAssessment(block_id=block_id, evaluation_mode=mode, criteria=criteria)
            for block_id, mode, criteria in INTRO_ASSESSMENTS
        ]
        by_id = {block.id: block for block in blocks if block.type in {"multiple_choice", "text_input", "practice"}}
        if by_id.keys() != {record.block_id for record in records}:
            raise ValueError("The introductory lesson block IDs changed")
        for record in records:
            block = by_id[record.block_id]
            if record.evaluation_mode == "choice":
                if block.type != "multiple_choice" or record.criteria["expected"] not in {
                    option.id for option in block.content.options
                }:
                    raise ValueError("The introductory lesson answer options changed")
            elif block.type not in {"text_input", "practice"}:
                raise ValueError("An open exercise changed type")
        return blocks, records

    def generate_custom_course(self, topic: str, goal: str, level: str):
        if not self._slots.acquire(blocking=False):
            raise AssessmentUnavailable("AI generation is busy")
        try:
            async def generate():
                course = await self.module.generate_course(self.provider, topic=topic, goal=goal, level=level)
                stage = course["stages"][0]
                first = stage["lessons"][0]
                lesson = await self.module.generate_lesson(
                    self.provider, topic=topic, goal=goal, level=level, course_title=course["title"],
                    stage_title=stage["title"], lesson_title=first["title"], lesson_objective=first["objective"],
                )
                blocks, assessments = validate_generated_lesson(lesson["blocks"], lesson["assessments"])
                return course, blocks, assessments

            return asyncio.run(generate())
        except (self.module.ProviderError, ValueError, TypeError, KeyError, IndexError):
            raise AssessmentUnavailable("AI course generation failed") from None
        finally:
            self._slots.release()

    def generate_custom_lesson(self, *, topic, goal, level, course_title, stage_title, lesson_title, lesson_objective):
        if not self._slots.acquire(blocking=False):
            raise AssessmentUnavailable("AI generation is busy")
        try:
            lesson = asyncio.run(self.module.generate_lesson(
                self.provider, topic=topic, goal=goal, level=level, course_title=course_title,
                stage_title=stage_title, lesson_title=lesson_title, lesson_objective=lesson_objective,
            ))
            return validate_generated_lesson(lesson["blocks"], lesson["assessments"])
        except (self.module.ProviderError, ValueError, TypeError, KeyError):
            raise AssessmentUnavailable("AI lesson generation failed") from None
        finally:
            self._slots.release()

    def evaluate_answer(
        self, block: PublicBlock, answer: ChoiceValue | TextValue, private_assessment: PrivateAssessment,
    ) -> EvaluationResult:
        if private_assessment.evaluation_mode != "semantic":
            if private_assessment.evaluation_mode == "choice" and "hint" not in private_assessment.criteria:
                correct = (
                    isinstance(answer, ChoiceValue)
                    and answer.option_id == private_assessment.criteria["expected"]
                )
                return EvaluationResult(
                    is_correct=correct, feedback="Верно." if correct else "Пока неверно.", hint=None,
                )
            return super().evaluate_answer(block, answer, private_assessment)
        if block.type not in {"text_input", "practice"} or not isinstance(answer, TextValue):
            raise RuntimeError("Semantic assessment requires an open exercise")
        if not answer.text.strip():
            return EvaluationResult(is_correct=False, feedback="Ответ пустой.", hint=str(private_assessment.criteria.get("hint", "Перечитайте условие и попробуйте ещё раз.")))

        if not self._slots.acquire(blocking=False):
            logger.warning("AI grading skipped: all AI slots are busy")
            raise AssessmentUnavailable("AI grader is busy")
        try:
            correct = asyncio.run(self.module.evaluate_answer(
                self.provider, question=block.content.prompt, answer=answer.text,
                criteria=str(private_assessment.criteria["rubric"]),
            ))
        except self.module.ProviderError as error:
            logger.warning("AI grading failed: %s", failure_reason(error))
            raise AssessmentUnavailable("AI grader did not return a result") from None
        except ValueError:
            raise AssessmentInputError("The AI grader could not accept this answer") from None
        finally:
            self._slots.release()
        return EvaluationResult(
            is_correct=correct, feedback="Верно." if correct else "Пока неверно.",
            hint=None if correct else str(private_assessment.criteria.get("hint", "Перечитайте условие и попробуйте ещё раз.")),
        )
