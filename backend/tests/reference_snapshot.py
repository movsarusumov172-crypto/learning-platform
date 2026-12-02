"""Preserve coverage for paths saved before the catalog replacement."""

from pathlib import Path

from app.database.connection import connect
from app.database.learning_store import path_lessons
from app.services.learning import save_content
from app.services.lesson_engine import LessonContext
from app.services.reference_course import ReferenceCourse


def seed_reference_snapshot(database: Path, path_id: str) -> None:
    reference = ReferenceCourse()
    with connect(database, write=True) as connection:
        lessons = path_lessons(connection, path_id)
        for lesson, (key, title) in zip(lessons, reference.lessons):
            blocks, assessments = reference.generate_lesson(
                LessonContext(key, "Python", "beginner", "Learn variables")
            )
            connection.execute(
                "DELETE FROM assessment_records WHERE lesson_id = ?", (lesson["id"],)
            )
            connection.execute("DELETE FROM lesson_blocks WHERE lesson_id = ?", (lesson["id"],))
            connection.execute("UPDATE lessons SET title = ? WHERE id = ?", (title, lesson["id"]))
            save_content(connection, lesson["id"], blocks, assessments)
