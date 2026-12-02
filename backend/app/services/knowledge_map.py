"""Read-only evidence summaries; lessons are provisional topic boundaries."""

from datetime import datetime, timezone

from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.database.learning_store import owned_path
from app.services.errors import ApiError


def knowledge_map(service, credentials, path_id):
    with connect(service.database_path) as db:
        owner = require_learning_owner(db, credentials)
        path = owned_path(db, owner, path_id)
        if path is None:
            raise ApiError(404, "path_not_found", "Learning path not found.")
        lessons = db.execute("""SELECT l.id,l.title,l.objective,s.id AS stage_id,s.title AS stage_title
            FROM stages s JOIN lessons l ON l.stage_id=s.id WHERE s.path_id=?
            ORDER BY s.position,l.position""", (path_id,)).fetchall()
        events = db.execute("""SELECT e.id,e.lesson_id,e.block_id,e.source,e.source_id,e.is_correct,e.created_at
            FROM answer_events e JOIN lessons l ON l.id=e.lesson_id
            JOIN stages s ON s.id=l.stage_id WHERE s.path_id=? ORDER BY e.id""", (path_id,)).fetchall()
        due = {row[0] for row in db.execute("""SELECT DISTINCT r.lesson_id FROM review_items r
            JOIN lessons l ON l.id=r.lesson_id JOIN stages s ON s.id=l.stage_id
            WHERE s.path_id=? AND r.due_at<=unixepoch()""", (path_id,))}
    by_lesson = {}
    for event in events:
        by_lesson.setdefault(event['lesson_id'], []).append(event)
    nodes = []
    for lesson in lessons:
        records = by_lesson.get(lesson['id'], [])
        latest = {event['block_id']: event for event in records}
        correct = sum(bool(event['is_correct']) for event in records)
        count = len(records)
        observed_accuracy = round(100 * sum(bool(event['is_correct']) for event in latest.values()) / len(latest), 1) if latest else None
        mastery = observed_accuracy if len(latest) >= 3 else None
        if not latest:
            status, action = 'not_started', 'Изучите материал и выполните задания.'
        elif len(latest) < 3:
            status, action = 'learning', 'Выполните больше разных заданий для надёжной оценки.'
        elif mastery < 60:
            status, action = 'weak', 'Повторите материал и исправьте ошибки.'
        elif lesson['id'] in due:
            status, action = 'needs_review', 'Повторите задания, срок повторения которых наступил.'
        elif mastery < 85:
            status, action = 'understood', 'Закрепите материал дополнительной практикой.'
        else:
            status, action = 'mastered', 'Продолжайте обучение и возвращайтесь к повторению по расписанию.'
        last = max((event['created_at'] for event in records), default=None)
        nodes.append({
            'id': lesson['id'], 'title': lesson['title'], 'description': lesson['objective'],
            'lesson_ids': [lesson['id']], 'stage_id': lesson['stage_id'], 'stage_title': lesson['stage_title'],
            'difficulty': None, 'mastery_percent': mastery, 'status': status,
            'correct_answers': correct, 'incorrect_answers': count-correct,
            'attempts': len({(event['source'], event['source_id']) for event in records}),
            'observed_accuracy_percent': observed_accuracy,
            'distinct_exercises': len(latest), 'last_assessed_at': datetime.fromtimestamp(last, timezone.utc).isoformat() if last is not None else None,
            'recommended_action': action,
        })
    return {'path_id': path_id, 'nodes': nodes, 'edges': [], 'limitations': [
        'Урок используется как приблизительная граница темы; подтверждённые зависимости тем отсутствуют.',
        'Диагностика, сложность и подсказки не связаны с отдельными темами в сохранённых данных.',
        'Процент описывает последние ответы по разным заданиям и не является объективной оценкой знаний.',
    ]}
