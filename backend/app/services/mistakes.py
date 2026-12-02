import json
from hashlib import sha256
from datetime import datetime, timezone
from pydantic import Field

from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.database.learning_store import owned_lesson
from app.models import ContractModel
from app.models.submission import ChoiceValue, TextValue, validate_submission
from app.services.errors import ApiError
from app.services.learning import public_lesson
from app.services.lesson_engine import PrivateAssessment


class Mistake(ContractModel):
    attempt_id: int
    occurred_at: str
    path_id: str
    lesson_id: str
    lesson_title: str
    block_id: str
    block: dict | None
    feedback: str
    hint: str | None


class MistakeSummary(ContractModel):
    corrected: int
    unresolved: int
    total: int
    corrected_percent: float | None


class MistakeHistoryItem(ContractModel):
    event_id: int
    source: str
    is_correct: bool
    feedback: str
    hint: str | None
    answer: ChoiceValue | TextValue | None
    occurred_at: str


class RetryRequest(ContractModel):
    request_id: str = Field(min_length=1, max_length=100)
    value: ChoiceValue | TextValue


class RetryResult(ContractModel):
    lesson_id: str
    block_id: str
    is_correct: bool
    feedback: str
    hint: str | None = None


def mistakes(service, credentials, path_id=None, topic=None, status="unresolved"):
    with connect(service.database_path) as connection:
        owner = require_learning_owner(connection, credentials)
        rows = connection.execute(
            """SELECT e.*, b.public_json, l.title AS lesson_title, s.path_id, p.topic
            FROM answer_events e
            JOIN lessons l ON l.id=e.lesson_id JOIN stages s ON s.id=l.stage_id
            JOIN learning_paths p ON p.id=s.path_id
            JOIN lesson_blocks b ON b.lesson_id=e.lesson_id AND b.block_id=e.block_id
            WHERE p.guest_id=? AND p.lifecycle!='deleted'
              AND (? IS NULL OR p.id=?) AND (? IS NULL OR p.topic=?)
              AND e.id=(SELECT MAX(e2.id) FROM answer_events e2 WHERE e2.lesson_id=e.lesson_id AND e2.block_id=e.block_id)
              AND EXISTS(SELECT 1 FROM answer_events e3 WHERE e3.lesson_id=e.lesson_id AND e3.block_id=e.block_id AND e3.is_correct=0)
              AND (?='all' OR e.is_correct=?)
            ORDER BY e.id DESC""",
            (owner, path_id, path_id, topic, topic, status, int(status == "corrected")),
        ).fetchall()
        return [{"attempt_id": connection.execute("SELECT MAX(id) FROM attempts WHERE lesson_id=?", (row["lesson_id"],)).fetchone()[0] or row["source_id"], "occurred_at": datetime.fromtimestamp(row["created_at"], timezone.utc).isoformat().replace("+00:00", "Z"),
                 "path_id": row["path_id"], "lesson_id": row["lesson_id"], "lesson_title": row["lesson_title"],
                 "block_id": row["block_id"], "block": json.loads(row["public_json"]),
                 "feedback": row["feedback"], "hint": row["hint"]} for row in rows]


def mistake_summary(service, credentials, path_id=None, topic=None):
    with connect(service.database_path) as connection:
        owner = require_learning_owner(connection, credentials)
        rows = connection.execute(
            """SELECT e.is_correct FROM answer_events e
            JOIN lessons l ON l.id=e.lesson_id JOIN stages s ON s.id=l.stage_id
            JOIN learning_paths p ON p.id=s.path_id
            WHERE p.guest_id=? AND p.lifecycle!='deleted'
              AND (? IS NULL OR p.id=?) AND (? IS NULL OR p.topic=?)
              AND e.id=(SELECT MAX(e2.id) FROM answer_events e2 WHERE e2.lesson_id=e.lesson_id AND e2.block_id=e.block_id)
              AND EXISTS(SELECT 1 FROM answer_events e3 WHERE e3.lesson_id=e.lesson_id AND e3.block_id=e.block_id AND e3.is_correct=0)""",
            (owner, path_id, path_id, topic, topic),
        ).fetchall()
        corrected = sum(row["is_correct"] for row in rows)
        total = len(rows)
        return MistakeSummary(corrected=corrected, unresolved=total-corrected, total=total,
                              corrected_percent=round(100 * corrected / total, 2) if total else None)


def mistake_history(service, credentials, lesson_id, block_id):
    with connect(service.database_path) as connection:
        owner = require_learning_owner(connection, credentials)
        if owned_lesson(connection, owner, lesson_id) is None:
            raise ApiError(404, "lesson_not_found", "Lesson not found.")
        has_error = connection.execute(
            "SELECT 1 FROM answer_events WHERE lesson_id=? AND block_id=? AND is_correct=0 LIMIT 1",
            (lesson_id, block_id),
        ).fetchone()
        if not has_error:
            raise ApiError(404, "mistake_not_found", "Mistake not found.")
        rows = connection.execute(
            "SELECT * FROM answer_events WHERE lesson_id=? AND block_id=? ORDER BY id",
            (lesson_id, block_id),
        ).fetchall()
        return [MistakeHistoryItem(event_id=row["id"], source=row["source"], is_correct=bool(row["is_correct"]),
                feedback=row["feedback"], hint=row["hint"], answer=json.loads(row["answer_json"]) if row["answer_json"] else None,
                occurred_at=datetime.fromtimestamp(row["created_at"], timezone.utc).isoformat().replace("+00:00", "Z"))
                for row in rows]


def retry_mistake(service, credentials, lesson_id, block_id, request):
    canonical = request.value.model_dump_json()
    digest = sha256(canonical.encode()).hexdigest()
    def previous(connection):
        row=connection.execute('SELECT answer_hash, result_json FROM mistake_retries WHERE lesson_id=? AND block_id=? AND request_id=?', (lesson_id, block_id, request.request_id)).fetchone()
        if row:
            if row['answer_hash'] != digest:
                raise ApiError(409, 'request_conflict', 'Request ID was already used with a different answer.')
            return RetryResult.model_validate_json(row['result_json'])
        return None
    with connect(service.database_path) as connection:
        lesson=owned_lesson(connection, require_learning_owner(connection, credentials), lesson_id)
        if lesson is None:
            raise ApiError(404, 'lesson_not_found', 'Lesson not found.')
        replay=previous(connection)
        if replay:
            return replay
        error_exists = connection.execute('SELECT 1 FROM answer_events WHERE lesson_id=? AND block_id=? AND is_correct=0 LIMIT 1', (lesson_id,block_id)).fetchone() is not None
        if not error_exists:
            raise ApiError(404, 'mistake_not_found', 'Mistake not found.')
        public=public_lesson(connection, lesson, lesson['status'])
        try:
            submission=validate_submission(public, {'answers':[{'block_id':block_id, 'value':request.value.model_dump()}]})
        except ValueError:
            raise ApiError(422, 'invalid_answers', 'Answer does not match the exercise.') from None
        block=next(b for b in public.blocks if b.id==block_id)
        row=connection.execute('SELECT private_json FROM assessment_records WHERE lesson_id=? AND block_id=?', (lesson_id,block_id)).fetchone()
        private=PrivateAssessment.model_validate_json(row['private_json'])
    evaluation=service.engine.evaluate_answer(block, submission.answers[0].value, private)
    response=RetryResult(lesson_id=lesson_id, block_id=block_id, is_correct=evaluation.is_correct, feedback=evaluation.feedback, hint=evaluation.hint)
    with connect(service.database_path, write=True) as connection:
        if owned_lesson(connection, require_learning_owner(connection, credentials), lesson_id) is None:
            raise ApiError(404, 'lesson_not_found', 'Lesson not found.')
        replay=previous(connection)
        if replay:
            return replay
        cursor=connection.execute('INSERT INTO mistake_retries (lesson_id,block_id,request_id,answer_hash,result_json) VALUES (?,?,?,?,?)', (lesson_id,block_id,request.request_id,digest,response.model_dump_json()))
        from app.services.answer_events import record_event
        record_event(connection, lesson_id, block_id, 'mistake', cursor.lastrowid, response.is_correct, response.feedback, response.hint, request.value.model_dump_json())
    return response
