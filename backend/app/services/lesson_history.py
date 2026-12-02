"""Recently completed lessons with their titles, for the learner's activity history."""

from app.database.connection import connect
from app.database.identity import Credentials, require_learning_owner
from app.models import ContractModel

MAX_HISTORY_ITEMS = 50


class HistoryItem(ContractModel):
    path_id: str
    lesson_id: str
    lesson_title: str
    course_title: str
    completed_at: int


def lesson_history(service, credentials: Credentials, limit: int) -> list[HistoryItem]:
    """The first completion of each lesson, newest first; deleted courses are left out."""
    with connect(service.database_path) as connection:
        owner = require_learning_owner(connection, credentials)
        rows = connection.execute(
            """
            SELECT lp.id AS path_id, l.id AS lesson_id, l.title AS lesson_title,
                   lp.title AS course_title, min(a.created_at) AS completed_at
            FROM attempts a
            JOIN lessons l ON l.id = a.lesson_id
            JOIN stages s ON s.id = l.stage_id
            JOIN learning_paths lp ON lp.id = s.path_id
            WHERE lp.guest_id = ? AND lp.lifecycle != 'deleted'
              AND json_extract(a.result_json, '$.status') = 'completed'
            GROUP BY l.id
            ORDER BY completed_at DESC, l.id
            LIMIT ?
            """,
            (owner, min(limit, MAX_HISTORY_ITEMS)),
        ).fetchall()
    return [HistoryItem.model_validate(dict(row)) for row in rows]
