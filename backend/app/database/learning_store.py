from sqlite3 import Connection, Row


def owned_path(connection: Connection, guest_id: int, path_id: str) -> Row | None:
    return connection.execute(
        "SELECT * FROM learning_paths WHERE id = ? AND guest_id = ? AND lifecycle != 'deleted'",
        (path_id, guest_id),
    ).fetchone()


def owned_lesson(connection: Connection, guest_id: int, lesson_id: str) -> Row | None:
    return connection.execute(
        """
        SELECT l.id, l.title, l.objective, s.path_id, s.title AS stage_title, p.status,
               lp.topic, lp.learning_goal, lp.current_level, lp.title AS path_title
        FROM lessons l
        JOIN stages s ON s.id = l.stage_id
        JOIN learning_paths lp ON lp.id = s.path_id
        JOIN lesson_progress p ON p.lesson_id = l.id
        WHERE l.id = ? AND lp.guest_id = ? AND lp.lifecycle != 'deleted'
        """,
        (lesson_id, guest_id),
    ).fetchone()


def path_lessons(connection: Connection, path_id: str) -> list[Row]:
    return connection.execute(
        """
        SELECT l.id, l.title, s.id AS stage_id, s.title AS stage_title, p.status
        FROM stages s
        JOIN lessons l ON l.stage_id = s.id
        JOIN lesson_progress p ON p.lesson_id = l.id
        WHERE s.path_id = ?
        ORDER BY s.position, l.position
        """,
        (path_id,),
    ).fetchall()


def set_status(connection: Connection, lesson_id: str, status: str) -> None:
    connection.execute(
        "UPDATE lesson_progress SET status = ? WHERE lesson_id = ?", (status, lesson_id)
    )
