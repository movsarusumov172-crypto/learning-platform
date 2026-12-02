"""Persist diagnostic completion and explicit decisions independently of lesson progress."""

import json
from sqlite3 import Connection, Row
from typing import TYPE_CHECKING
from uuid import uuid4

from app.database.connection import connect
from app.database.identity import Credentials, require_learning_owner
from app.database.learning_store import owned_path
from app.models.diagnostic import DiagnosticLevelChange
from app.services.diagnostic import WARNING
from app.services.directions import starter_direction_for_topic
from app.services.errors import ApiError
from app.services.starter_courses import starter_program

if TYPE_CHECKING:
    from app.services.learning import LearningService

REQUIRED_DIAGNOSTIC_LESSONS = 3
MINIMUM_ERRORS_FOR_WARNING = 4
MINIMUM_WARNING_LESSONS_FOR_DOWNGRADE = 2

LOWER_LEVELS = {"hard": ["normal", "easy", "stay"], "normal": ["easy", "stay"],
                "easy": ["beginner", "stay"]}
COURSE_LEVELS = {"normal": "intermediate", "easy": "beginner", "beginner": "beginner"}


def _require_path(connection: Connection, credentials: Credentials, path_id: str) -> Row:
    owner = require_learning_owner(connection, credentials)
    path = owned_path(connection, owner, path_id)
    if path is None:
        raise ApiError(404, "path_not_found", "Learning path not found.")
    return path


def _last_result(connection: Connection, row: Row) -> dict | None:
    if row["completion_json"] is not None:
        return json.loads(row["completion_json"])
    attempt = connection.execute(
        "SELECT result_json FROM diagnostic_attempts "
        "WHERE diagnostic_id = ? ORDER BY id DESC LIMIT 1",
        (row["id"],),
    ).fetchone()
    return json.loads(attempt["result_json"]) if attempt else None


def state_for_path(connection: Connection, path: Row) -> dict:
    level = path["diagnostic_level"]
    if level is None:
        latest = connection.execute(
            "SELECT level FROM diagnostics WHERE path_id = ? ORDER BY rowid DESC LIMIT 1",
            (path["id"],),
        ).fetchone()
        level = latest["level"] if latest else None
    rows = connection.execute(
        "SELECT * FROM diagnostics WHERE path_id = ? AND level = ? ORDER BY lesson_number",
        (path["id"], level),
    ).fetchall()
    completed = sum(bool(row["completed"]) for row in rows)
    result = _last_result(connection, rows[-1]) if rows else None
    decision_id = None
    if rows and rows[-1]["completed"] and result and result["suggest_lower_level"]:
        choice = connection.execute(
            "SELECT 1 FROM diagnostic_choices WHERE diagnostic_id = ?", (rows[-1]["id"],)
        ).fetchone()
        if choice is None:
            decision_id = rows[-1]["id"]
    status = "ready"
    if level is None:
        status = "not_required"
    elif decision_id is not None:
        status = "decision_required"
    elif completed == REQUIRED_DIAGNOSTIC_LESSONS:
        status = "completed"
    elif rows and not rows[-1]["completed"]:
        status = "in_progress"
    return {
        "status": status, "level": level, "completed_lessons": completed,
        "lesson_access": path["diagnostic_level"] is None or status == "completed",
        "warning": result["warning"] if result else None,
        "suggest_lower_level": decision_id is not None,
        "allowed_levels": LOWER_LEVELS[level] if decision_id is not None else [],
        "decision_lesson_id": decision_id,
    }


def get_diagnostic_state(
    service: "LearningService", credentials: Credentials, path_id: str
) -> dict:
    with connect(service.database_path) as connection:
        return state_for_path(connection, _require_path(connection, credentials, path_id))


def require_lesson_access(connection: Connection, credentials: Credentials, path_id: str) -> None:
    state = state_for_path(connection, _require_path(connection, credentials, path_id))
    if not state["lesson_access"]:
        raise ApiError(409, "diagnostic_required", "Complete the required diagnostics first.")


def _incorrect_ids(results: list[dict]) -> set[str]:
    return {result["block_id"] for result in results if not result["is_correct"]}


def assessment_result(
    connection: Connection, row: Row, results: list[dict], *, completed: bool
) -> dict:
    wrong_ids = _incorrect_ids(results)
    for attempt in connection.execute(
        "SELECT result_json FROM exercise_attempts WHERE diagnostic_id = ?", (row["id"],)
    ):
        wrong_ids.update(_incorrect_ids([json.loads(attempt["result_json"])]))
    for attempt in connection.execute(
        "SELECT result_json FROM diagnostic_attempts WHERE diagnostic_id = ?", (row["id"],)
    ):
        wrong_ids.update(_incorrect_ids(json.loads(attempt["result_json"])["results"]))
    errors_by_lesson: dict[str, set[str]] = {}
    for attempt in connection.execute(
        "SELECT d.id, a.result_json FROM diagnostics d "
        "JOIN diagnostic_attempts a ON a.diagnostic_id = d.id "
        "WHERE d.path_id = ? AND d.level = ? AND d.completed = 1",
        (row["path_id"], row["level"]),
    ):
        errors_by_lesson.setdefault(attempt["id"], set()).update(
            _incorrect_ids(json.loads(attempt["result_json"])["results"])
        )
    if completed:
        errors_by_lesson[row["id"]] = wrong_ids
    for attempt in connection.execute(
        "SELECT a.diagnostic_id, a.result_json FROM exercise_attempts a "
        "JOIN diagnostics d ON d.id = a.diagnostic_id "
        "WHERE d.path_id = ? AND d.level = ? AND d.completed = 1",
        (row["path_id"], row["level"]),
    ):
        errors_by_lesson.setdefault(attempt["diagnostic_id"], set()).update(
            _incorrect_ids([json.loads(attempt["result_json"])])
        )
    high_error_lessons = sum(
        len(errors) >= MINIMUM_ERRORS_FOR_WARNING for errors in errors_by_lesson.values()
    )
    has_warning = len(wrong_ids) >= MINIMUM_ERRORS_FOR_WARNING
    suggest = (
        completed and has_warning and
        high_error_lessons >= MINIMUM_WARNING_LESSONS_FOR_DOWNGRADE
    )
    return {
        "lesson_id": row["id"], "level": row["level"], "lesson_number": row["lesson_number"],
        "status": "completed" if completed else "in_progress", "results": results,
        "incorrect_count": len(wrong_ids), "warning": WARNING if has_warning else None,
        "suggest_lower_level": suggest,
        "allowed_levels": LOWER_LEVELS[row["level"]] if suggest else [],
    }


def complete_diagnostic(
    service: "LearningService", credentials: Credentials, path_id: str, diagnostic_id: str
) -> dict:
    with connect(service.database_path, write=True) as connection:
        _require_path(connection, credentials, path_id)
        row = connection.execute(
            "SELECT * FROM diagnostics WHERE id = ? AND path_id = ?", (diagnostic_id, path_id)
        ).fetchone()
        if row is None:
            raise ApiError(404, "diagnostic_not_found", "Diagnostic lesson not found.")
        previous = _last_result(connection, row)
        if previous is None:
            raise ApiError(409, "diagnostic_not_submitted", "Submit all seven answers first.")
        if row["completed"] and row["completion_json"] is not None:
            return previous
        result = assessment_result(connection, row, previous["results"], completed=True)
        connection.execute(
            "UPDATE diagnostics SET completed = 1, completion_json = ? WHERE id = ?",
            (json.dumps(result), diagnostic_id),
        )
        return result


def choose_diagnostic_level(
    service: "LearningService", credentials: Credentials, selection: DiagnosticLevelChange
) -> dict:
    # Import at the transition boundary: LearningService also uses this module for access checks.
    from app.services.learning import save_starter_stage

    path_id, diagnostic_id, selected = selection.path_id, selection.lesson_id, selection.level
    with connect(service.database_path) as connection:
        path = _require_path(connection, credentials, path_id)
        direction = starter_direction_for_topic(path["topic"])
    program = None
    if selected != "stay":
        if direction is None:
            raise ApiError(503, "generation_unavailable", "A replacement course is unavailable.")
        if selected not in COURSE_LEVELS:
            raise ApiError(422, "invalid_level", "Unsupported diagnostic level choice.")
        program = starter_program(direction, COURSE_LEVELS[selected])

    with connect(service.database_path, write=True) as connection:
        path = _require_path(connection, credentials, path_id)
        previous = connection.execute(
            "SELECT selected_level, next_path_id FROM diagnostic_choices WHERE diagnostic_id = ?",
            (diagnostic_id,),
        ).fetchone()
        # Ownership is checked before looking up an idempotent decision.
        row = connection.execute(
            "SELECT id FROM diagnostics WHERE id = ? AND path_id = ?", (diagnostic_id, path_id)
        ).fetchone()
        if row is None:
            raise ApiError(404, "diagnostic_not_found", "Diagnostic lesson not found.")
        if previous is not None:
            if previous["selected_level"] != selected:
                raise ApiError(409, "diagnostic_choice_conflict", "A different choice is saved.")
            return {"selected_level": selected, "path_id": previous["next_path_id"]}
        state = state_for_path(connection, path)
        if state["decision_lesson_id"] != diagnostic_id or selected not in state["allowed_levels"]:
            raise ApiError(
                409, "diagnostic_choice_not_allowed", "This level choice is unavailable."
            )
        next_path_id = None
        if program is not None:
            next_path_id = uuid4().hex
            diagnostic_level = None if selected == "beginner" else selected
            connection.execute(
                "INSERT INTO learning_paths "
                "(id, guest_id, title, topic, current_level, learning_goal, diagnostic_level) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (next_path_id, path["guest_id"], program.title, path["topic"],
                 COURSE_LEVELS[selected], path["learning_goal"], diagnostic_level),
            )
            for position, stage in enumerate(program.stages):
                save_starter_stage(connection, next_path_id, position, stage)
        connection.execute(
            "INSERT INTO diagnostic_choices (diagnostic_id, selected_level, next_path_id) "
            "VALUES (?, ?, ?)", (diagnostic_id, selected, next_path_id),
        )
        return {"selected_level": selected, "path_id": next_path_id}
