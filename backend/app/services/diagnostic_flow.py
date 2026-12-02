import asyncio
import json
import logging
from hashlib import sha256
from uuid import uuid4

from app.database.connection import connect
from app.database.identity import Credentials, require_learning_owner
from app.database.learning_store import owned_path
from app.models.lesson import PublicLesson
from app.models.submission import ChoiceValue
from app.models.diagnostic import UnknownValue, validate_diagnostic_submission
from app.services.diagnostic_state import assessment_result, state_for_path
from app.services.errors import ApiError
from app.services.published_engine import PublishedEngineCourse, failure_reason
from app.services.starter_courses import starter_diagnostic


logger = logging.getLogger(__name__)


def owned_diagnostic(connection, credentials: Credentials, path_id: str, diagnostic_id: str | None = None):
    owner = require_learning_owner(connection, credentials)
    path = owned_path(connection, owner, path_id)
    if path is None:
        raise ApiError(404, "path_not_found", "Learning path not found.")
    row = None
    if diagnostic_id is not None:
        row = connection.execute("SELECT * FROM diagnostics WHERE id = ? AND path_id = ?", (diagnostic_id, path_id)).fetchone()
        if row is None:
            raise ApiError(404, "diagnostic_not_found", "Diagnostic lesson not found.")
    return path, row


def public_diagnostic(row) -> dict:
    return PublicLesson.model_validate({
        "contract_version": "1.0", "id": row["id"], "path_id": row["path_id"],
        "title": "Проверка уровня", "status": "completed" if row["completed"] else "in_progress",
        "blocks": json.loads(row["blocks_json"]),
    }).to_public_payload()


def start_diagnostic(service, credentials: Credentials, path_id: str, level: str) -> dict:
    with connect(service.database_path) as connection:
        path, _ = owned_diagnostic(connection, credentials, path_id)
        state = state_for_path(connection, path)
        if path["diagnostic_level"] is not None and level != path["diagnostic_level"]:
            raise ApiError(409, "diagnostic_level_mismatch", "Use the selected diagnostic level.")
        if state["status"] == "decision_required":
            raise ApiError(409, "diagnostic_choice_required", "Choose how to continue first.")
        rows = connection.execute(
            "SELECT * FROM diagnostics WHERE path_id = ? AND level = ? ORDER BY lesson_number", (path_id, level),
        ).fetchall()
        if rows and not rows[-1]["completed"]:
            return public_diagnostic(rows[-1])
        if len(rows) >= 3:
            raise ApiError(409, "diagnostic_complete", "Diagnostics for this level are complete.")
        previous = tuple(block["content"]["prompt"] for row in rows for block in json.loads(row["blocks_json"]))
        number = len(rows) + 1

    draft = starter_diagnostic(
        path["topic"], current_level=path["current_level"], difficulty=level, lesson_number=number
    )
    if draft is None:
        engine = service.engine
        if not isinstance(engine, PublishedEngineCourse):
            raise ApiError(503, "diagnostic_unavailable", "Diagnostics are temporarily unavailable.")
        if not engine._slots.acquire(blocking=False):
            raise ApiError(429, "diagnostic_busy", "Diagnostics are busy. Try again later.")
        try:
            draft = asyncio.run(engine.module.generate_diagnostic_lesson(
                engine.provider, topic=path["topic"], goal=path["learning_goal"], level=level,
                lesson_number=number, previous_questions=previous,
            ))
        except (engine.module.ProviderError, ValueError, TypeError, KeyError) as error:
            logger.warning("AI diagnostic lesson failed: %s", failure_reason(error))
            raise ApiError(503, "diagnostic_unavailable", "Diagnostics are temporarily unavailable.") from None
        finally:
            engine._slots.release()
    generated = PublicLesson.model_validate({
        "contract_version": "1.0", "id": uuid4().hex, "path_id": path_id,
        "title": "Проверка уровня", "status": "in_progress", "blocks": draft["blocks"],
    })

    with connect(service.database_path, write=True) as connection:
        owned_diagnostic(connection, credentials, path_id)
        current = connection.execute(
            "SELECT * FROM diagnostics WHERE path_id = ? AND level = ? ORDER BY lesson_number", (path_id, level),
        ).fetchall()
        if len(current) != len(rows):
            if current and not current[-1]["completed"]:
                return public_diagnostic(current[-1])
            raise ApiError(409, "diagnostic_changed", "Diagnostics changed. Try again.")
        connection.execute(
            "INSERT INTO diagnostics (id, path_id, level, lesson_number, blocks_json, assessments_json) VALUES (?, ?, ?, ?, ?, ?)",
            (generated.id, path_id, level, number, json.dumps(draft["blocks"]), json.dumps(draft["assessments"])),
        )
    return generated.to_public_payload()


def submit_diagnostic(service, credentials: Credentials, path_id: str, diagnostic_id: str, payload: object) -> dict:
    from app.models.submission import TextValue
    from app.models.workspace import ExerciseAddress
    from app.services.exercise_workspace import cached_evaluation

    with connect(service.database_path) as connection:
        path, row = owned_diagnostic(connection, credentials, path_id, diagnostic_id)
        lesson = PublicLesson.model_validate(public_diagnostic(row))
        try:
            submission = validate_diagnostic_submission(lesson, payload)
        except ValueError:
            raise ApiError(422, "invalid_answers", "Answers do not match diagnostic blocks.") from None
        if len(submission.answers) != 7:
            raise ApiError(422, "incomplete_submission", "Submit an answer for each of the seven blocks.")
        answers = {answer.block_id: answer.value for answer in submission.answers}
        canonical = json.dumps({key: value.model_dump() for key, value in answers.items()}, sort_keys=True)
        fingerprint = sha256(canonical.encode()).hexdigest()
        prior = connection.execute(
            "SELECT result_json FROM diagnostic_attempts WHERE diagnostic_id = ? AND fingerprint = ?",
            (diagnostic_id, fingerprint),
        ).fetchone()
        if prior:
            return json.loads(prior["result_json"])
        if row["completed"]:
            raise ApiError(409, "diagnostic_complete", "Diagnostic lesson is already complete.")
        criteria = {item["block_id"]: item for item in json.loads(row["assessments_json"])}
        checked_blocks = {
            block.id: cached_evaluation(
                connection, ExerciseAddress(path_id, diagnostic_id, block.id, diagnostic=True),
                answers[block.id],
            )
            for block in lesson.blocks if isinstance(answers[block.id], TextValue)
        }

    engine = service.engine
    results = []
    for block in lesson.blocks:
        answer = answers[block.id]
        record = criteria[block.id]
        checked = checked_blocks.get(block.id)
        if checked is not None:
            correct = checked.is_correct
        elif isinstance(answer, UnknownValue):
            correct = False
        elif isinstance(answer, ChoiceValue):
            correct = answer.option_id == record["correct_option_id"]
        elif not answer.text.strip():
            correct = False
        else:
            if not isinstance(engine, PublishedEngineCourse):
                raise ApiError(503, "diagnostic_unavailable", "Diagnostics are temporarily unavailable.")
            if not engine._slots.acquire(blocking=False):
                raise ApiError(429, "diagnostic_busy", "Diagnostics are busy. Try again later.")
            try:
                correct = asyncio.run(engine.module.evaluate_answer(
                    engine.provider, question=block.content.prompt, answer=answer.text, criteria=record["criteria"],
                ))
            except (engine.module.ProviderError, ValueError) as error:
                logger.warning("AI diagnostic grading failed: %s", failure_reason(error))
                raise ApiError(503, "diagnostic_unavailable", "Diagnostics are temporarily unavailable.") from None
            finally:
                engine._slots.release()
        results.append({"block_id": block.id, "is_correct": correct})

    with connect(service.database_path, write=True) as connection:
        _, current = owned_diagnostic(connection, credentials, path_id, diagnostic_id)
        prior = connection.execute(
            "SELECT result_json FROM diagnostic_attempts WHERE diagnostic_id = ? AND fingerprint = ?",
            (diagnostic_id, fingerprint),
        ).fetchone()
        if prior:
            return json.loads(prior["result_json"])
        if current["completed"]:
            raise ApiError(409, "diagnostic_complete", "Diagnostic lesson is already complete.")
        # Optional legacy diagnostics finish on submission; required tests finish explicitly.
        completed = path["diagnostic_level"] is None
        result = assessment_result(connection, current, results, completed=completed)
        if completed:
            connection.execute(
                "UPDATE diagnostics SET completed = 1, completion_json = ? WHERE id = ?",
                (json.dumps(result), diagnostic_id),
            )
        connection.execute("INSERT INTO diagnostic_attempts (diagnostic_id, fingerprint, result_json) VALUES (?, ?, ?)",
                           (diagnostic_id, fingerprint, json.dumps(result)))
        return result
