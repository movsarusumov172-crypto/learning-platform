import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from app.database.connection import connect
from app.database.identity import Credentials, require_learning_owner
from app.database.learning_store import owned_path
from app.services.errors import ApiError


def percent(part: int, total: int) -> float | None:
    return round(part * 100 / total, 2) if total else None


def statistics(path: Path, credentials: Credentials, path_id: str | None = None) -> dict:
    with connect(path) as connection:
        owner = require_learning_owner(connection, credentials)
        if path_id is not None and owned_path(connection, owner, path_id) is None:
            raise ApiError(404, "path_not_found", "Learning path not found.")
        paths = connection.execute(
            "SELECT id, title FROM learning_paths WHERE guest_id = ? AND lifecycle != 'deleted' AND (? IS NULL OR id = ?) ORDER BY rowid",
            (owner, path_id, path_id),
        ).fetchall()
        lessons = connection.execute(
            """SELECT l.id, l.title, s.path_id, p.status FROM learning_paths lp
               JOIN stages s ON s.path_id = lp.id JOIN lessons l ON l.stage_id = s.id
               JOIN lesson_progress p ON p.lesson_id = l.id
               WHERE lp.guest_id = ? AND lp.lifecycle != 'deleted' AND (? IS NULL OR lp.id = ?) ORDER BY s.position, l.position""",
            (owner, path_id, path_id),
        ).fetchall()
        attempts = connection.execute(
            """SELECT a.id, a.lesson_id, a.created_at, a.result_json, l.title AS lesson_title,
                      s.path_id, lp.title AS path_title
               FROM attempts a JOIN lessons l ON l.id = a.lesson_id
               JOIN stages s ON s.id = l.stage_id JOIN learning_paths lp ON lp.id = s.path_id
               WHERE lp.guest_id = ? AND lp.lifecycle != 'deleted' AND (? IS NULL OR lp.id = ?)
               ORDER BY a.created_at, a.id""",
            (owner, path_id, path_id),
        ).fetchall()
        blocks = {
            (row["lesson_id"], row["block_id"]): json.loads(row["public_json"])
            for row in connection.execute(
                """SELECT b.lesson_id, b.block_id, b.public_json FROM lesson_blocks b
                   JOIN lessons l ON l.id = b.lesson_id JOIN stages s ON s.id = l.stage_id
                   JOIN learning_paths lp ON lp.id = s.path_id
                   WHERE lp.guest_id = ? AND lp.lifecycle != 'deleted' AND (? IS NULL OR lp.id = ?)""", (owner, path_id, path_id),
            )
        }

    course_counts = defaultdict(lambda: {"total": 0, "completed": 0})
    for lesson in lessons:
        counts = course_counts[lesson["path_id"]]
        counts["total"] += 1
        counts["completed"] += lesson["status"] == "completed"
    courses = []
    for course in paths:
        counts = course_counts[course["id"]]
        courses.append({
            "path_id": course["id"], "title": course["title"], "total_lessons": counts["total"],
            "completed_lessons": counts["completed"], "remaining_lessons": counts["total"] - counts["completed"],
            "completion_percent": percent(counts["completed"], counts["total"]),
        })

    days = defaultdict(lambda: {"attempts": 0, "correct_answers": 0, "incorrect_answers": 0})
    topics = {}
    errors = []
    correct = incorrect = 0
    for attempt in attempts:
        date = datetime.fromtimestamp(attempt["created_at"], timezone.utc).date().isoformat()
        day = days[date]
        day["attempts"] += 1
        key = (attempt["path_id"], attempt["lesson_id"])
        if key not in topics:
            topics[key] = {"path_id": key[0], "lesson_id": key[1], "title": attempt["lesson_title"],
                           "correct_answers": 0, "incorrect_answers": 0}
        topic = topics[key]
        for result in json.loads(attempt["result_json"])["results"]:
            field = "correct_answers" if result["is_correct"] else "incorrect_answers"
            day[field] += 1
            topic[field] += 1
            if result["is_correct"]:
                correct += 1
            else:
                incorrect += 1
                errors.append({
                    "attempt_id": str(attempt["id"]), "occurred_at": datetime.fromtimestamp(
                        attempt["created_at"], timezone.utc
                    ).isoformat().replace("+00:00", "Z"),
                    "path_id": key[0], "lesson_id": key[1], "lesson_title": attempt["lesson_title"],
                    "block_id": result["block_id"], "block": blocks.get((key[1], result["block_id"])),
                    "feedback": result["feedback"], "hint": result["hint"],
                })
    topic_list = []
    for topic in topics.values():
        topic["success_percent"] = percent(topic["correct_answers"], topic["correct_answers"] + topic["incorrect_answers"])
        topic_list.append(topic)
    # A topic is strong only if all recorded answers are correct; any error makes it weak.
    return {
        "courses": courses,
        "total_lessons": len(lessons),
        "completed_lessons": sum(row["status"] == "completed" for row in lessons),
        "remaining_lessons": sum(row["status"] != "completed" for row in lessons),
        "completion_percent": percent(sum(row["status"] == "completed" for row in lessons), len(lessons)),
        "correct_answers": correct, "incorrect_answers": incorrect,
        "success_percent": percent(correct, correct + incorrect),
        "activity": [{"date": date, **day} for date, day in sorted(days.items())],
        "strong_topics": [topic for topic in topic_list if topic["incorrect_answers"] == 0],
        "weak_topics": [topic for topic in topic_list if topic["incorrect_answers"] > 0],
        "errors": list(reversed(errors)),
    }
