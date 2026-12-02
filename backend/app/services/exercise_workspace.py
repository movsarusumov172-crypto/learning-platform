"""Persist editor configuration and per-exercise grading without executing source on the server."""

import asyncio
import json
from hashlib import sha256
from sqlite3 import Connection
from typing import TYPE_CHECKING

from app.ai_engine.practice_widgets import catalog_workspace, generate_practice_workspace
from app.ai_engine.engine import ProviderError
from app.database.connection import connect
from app.database.identity import Credentials
from app.models.lesson import PracticeBlock, PublicLesson
from app.models.submission import BlockResult, TextValue
from app.models.workspace import ExerciseAddress, PythonWorkspace, WorkspaceState
from app.services.diagnostic_flow import owned_diagnostic, public_diagnostic
from app.services.errors import ApiError
from app.services.lesson_engine import PrivateAssessment
from app.services.published_engine import PublishedEngineCourse

if TYPE_CHECKING:
    from app.services.learning import LearningService

MAX_SOURCE_LENGTH = 20000


def answer_fingerprint(value: TextValue) -> str:
    return sha256(value.text.encode()).hexdigest()


def cached_evaluation(
    connection: Connection, address: ExerciseAddress, value: TextValue
) -> BlockResult | None:
    row = connection.execute(
        "SELECT result_json FROM exercise_attempts "
        "WHERE lesson_id IS ? AND diagnostic_id IS ? AND block_id = ? AND fingerprint = ?",
        (*address.owner_ids, address.block_id, answer_fingerprint(value)),
    ).fetchone()
    return BlockResult.model_validate_json(row["result_json"]) if row else None


def save_selected_attempt(
    connection: Connection, address: ExerciseAddress, value: TextValue
) -> None:
    # Reusing a cached grade still selects this answer for restoration after a reload.
    connection.execute(
        "UPDATE exercise_attempts SET selected_order = ("
        "SELECT COALESCE(MAX(selected_order), 0) + 1 FROM exercise_attempts "
        "WHERE lesson_id IS ? AND diagnostic_id IS ? AND block_id = ?) "
        "WHERE lesson_id IS ? AND diagnostic_id IS ? AND block_id = ? AND fingerprint = ?",
        (*address.owner_ids, address.block_id, *address.owner_ids,
         address.block_id, answer_fingerprint(value)),
    )


def _exercise(
    connection: Connection, credentials: Credentials, address: ExerciseAddress
) -> tuple[PracticeBlock, PrivateAssessment, bool]:
    # Local import keeps LearningService's optional grading cache independent of this service.
    from app.services.learning import public_lesson, require_submittable_lesson

    if address.diagnostic:
        _, row = owned_diagnostic(connection, credentials, address.path_id, address.lesson_id)
        lesson = PublicLesson.model_validate(public_diagnostic(row))
        records = {record["block_id"]: record for record in json.loads(row["assessments_json"])}
        record = records.get(address.block_id)
        assessment = PrivateAssessment(
            block_id=address.block_id, evaluation_mode="semantic",
            criteria={"rubric": record["criteria"]},
        ) if record else None
        completed = bool(row["completed"])
    else:
        row = require_submittable_lesson(connection, credentials, address.lesson_id)
        if row["path_id"] != address.path_id:
            raise ApiError(404, "lesson_not_found", "Lesson not found.")
        lesson = public_lesson(connection, row, row["status"])
        record = connection.execute(
            "SELECT private_json FROM assessment_records WHERE lesson_id = ? AND block_id = ?",
            (address.lesson_id, address.block_id),
        ).fetchone()
        assessment = (
            PrivateAssessment.model_validate_json(record["private_json"]) if record else None
        )
        completed = row["status"] == "completed"
    block = next((block for block in lesson.blocks if block.id == address.block_id), None)
    if not isinstance(block, PracticeBlock) or block.content.language != "python":
        raise ApiError(422, "workspace_not_supported", "This block is not a Python exercise.")
    if assessment is None:
        raise ApiError(503, "assessment_unavailable", "Exercise assessment is missing.")
    return block, assessment, completed


def get_workspace(
    service: "LearningService", credentials: Credentials, address: ExerciseAddress
) -> WorkspaceState:
    with connect(service.database_path) as connection:
        block, _, _ = _exercise(connection, credentials, address)
        stored = connection.execute(
            "SELECT config_json FROM exercise_workspaces "
            "WHERE lesson_id IS ? AND diagnostic_id IS ? AND block_id = ?",
            (*address.owner_ids, address.block_id),
        ).fetchone()
    widget = PythonWorkspace.model_validate_json(stored["config_json"]) if stored else None
    if widget is None:
        widget = catalog_workspace(block.content.prompt)
        if widget is None:
            engine = service.engine
            if not isinstance(engine, PublishedEngineCourse):
                raise ApiError(503, "workspace_unavailable", "Editor setup is unavailable.")
            if not engine._slots.acquire(blocking=False):
                raise ApiError(429, "workspace_busy", "Editor setup is busy. Try again.")
            try:
                widget = asyncio.run(generate_practice_workspace(
                    engine.provider, prompt=block.content.prompt,
                ))
            except (engine.module.ProviderError, ProviderError, ValueError):
                raise ApiError(
                    503, "workspace_unavailable", "Editor setup is unavailable."
                ) from None
            finally:
                engine._slots.release()
    with connect(service.database_path, write=True) as connection:
        _exercise(connection, credentials, address)
        connection.execute(
            "INSERT OR IGNORE INTO exercise_workspaces "
            "(lesson_id, diagnostic_id, block_id, config_json) VALUES (?, ?, ?, ?)",
            (*address.owner_ids, address.block_id, widget.model_dump_json()),
        )
        config = connection.execute(
            "SELECT config_json FROM exercise_workspaces "
            "WHERE lesson_id IS ? AND diagnostic_id IS ? AND block_id = ?",
            (*address.owner_ids, address.block_id),
        ).fetchone()
        last = connection.execute(
            "SELECT answer_json, result_json FROM exercise_attempts "
            "WHERE lesson_id IS ? AND diagnostic_id IS ? AND block_id = ? "
            "ORDER BY selected_order DESC, id DESC LIMIT 1",
            (*address.owner_ids, address.block_id),
        ).fetchone()
        return WorkspaceState(
            widget=PythonWorkspace.model_validate_json(config["config_json"]),
            answer=TextValue.model_validate_json(last["answer_json"]) if last else None,
            result=BlockResult.model_validate_json(last["result_json"]) if last else None,
        )


def check_exercise(
    service: "LearningService", credentials: Credentials,
    address: ExerciseAddress, value: TextValue,
) -> BlockResult:
    if not value.text.strip() or len(value.text) > MAX_SOURCE_LENGTH:
        raise ApiError(422, "invalid_answers", "Python source must contain 1 to 20000 characters.")
    with connect(service.database_path, write=True) as connection:
        block, criteria, completed = _exercise(connection, credentials, address)
        previous = cached_evaluation(connection, address, value)
        if previous is not None:
            if not completed:
                save_selected_attempt(connection, address, value)
            return previous
        if completed:
            raise ApiError(409, "lesson_completed", "This exercise is already complete.")
    evaluated = service.engine.evaluate_answer(block, value, criteria)
    result = BlockResult(block_id=address.block_id, **evaluated.model_dump())
    with connect(service.database_path, write=True) as connection:
        _, _, completed = _exercise(connection, credentials, address)
        previous = cached_evaluation(connection, address, value)
        if previous is not None:
            if not completed:
                save_selected_attempt(connection, address, value)
            return previous
        if completed:
            raise ApiError(409, "lesson_completed", "This exercise is already complete.")
        connection.execute(
            "INSERT INTO exercise_attempts "
            "(lesson_id, diagnostic_id, block_id, fingerprint, answer_json, result_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (*address.owner_ids, address.block_id, answer_fingerprint(value),
             value.model_dump_json(), result.model_dump_json()),
        )
        save_selected_attempt(connection, address, value)
    return result
