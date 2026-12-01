import json
from hashlib import sha256
from pydantic import Field

from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.database.learning_store import owned_lesson
from app.models import ContractModel
from app.models.submission import ChoiceValue, TextValue, validate_submission
from app.services.errors import ApiError
from app.services.learning import public_lesson
from app.services.lesson_engine import PrivateAssessment
from app.services.statistics import statistics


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


class RetryRequest(ContractModel):
    request_id: str = Field(min_length=1, max_length=100)
    value: ChoiceValue | TextValue


class RetryResult(ContractModel):
    lesson_id: str
    block_id: str
    is_correct: bool
    feedback: str
    hint: str | None = None


def mistakes(service, credentials):
    errors = statistics(service.database_path, credentials)['errors']
    seen = set()
    result = []
    with connect(service.database_path) as connection:
        owner = require_learning_owner(connection, credentials)
        for error in errors:
            key = (error['lesson_id'], error['block_id'])
            if key in seen:
                continue
            seen.add(key)
            if owned_lesson(connection, owner, key[0]) is None:
                continue
            attempts = connection.execute('SELECT result_json FROM attempts WHERE lesson_id=? ORDER BY id DESC', (key[0],)).fetchall()
            latest = next((r for a in attempts for r in json.loads(a['result_json'])['results'] if r['block_id'] == key[1]), None)
            retry = connection.execute('SELECT result_json FROM mistake_retries WHERE lesson_id=? AND block_id=? ORDER BY id DESC LIMIT 1', key).fetchone()
            resolved = bool(latest and latest['is_correct']) or bool(retry and json.loads(retry['result_json'])['is_correct'])
            if not resolved:
                result.append(error)
    return result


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
        error_exists = any(not r['is_correct'] and r['block_id']==block_id for row in connection.execute('SELECT result_json FROM attempts WHERE lesson_id=?', (lesson_id,)) for r in json.loads(row['result_json'])['results'])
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
        connection.execute('INSERT INTO mistake_retries (lesson_id,block_id,request_id,answer_hash,result_json) VALUES (?,?,?,?,?)', (lesson_id,block_id,request.request_id,digest,response.model_dump_json()))
    return response
