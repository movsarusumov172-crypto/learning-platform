"""Ordered evaluations from all learning flows, recorded in their transaction."""

def record_event(connection, lesson_id, block_id, source, source_id, is_correct, feedback, hint, answer_json=None):
    previous = connection.execute(
        "SELECT is_correct FROM answer_events WHERE lesson_id=? AND block_id=? ORDER BY id DESC LIMIT 1",
        (lesson_id, block_id),
    ).fetchone()
    ever_correct = connection.execute(
        "SELECT 1 FROM answer_events WHERE lesson_id=? AND block_id=? AND is_correct=1 LIMIT 1",
        (lesson_id, block_id),
    ).fetchone()
    connection.execute(
        "INSERT INTO answer_events(lesson_id,block_id,source,source_id,is_correct,feedback,hint,created_at,answer_json) "
        "VALUES (?,?,?,?,?,?,?,unixepoch(),?)",
        (lesson_id, block_id, source, source_id, int(is_correct), feedback, hint, answer_json),
    )

    if is_correct and previous and not previous["is_correct"] and not ever_correct:
        from app.services.xp import award, configured_int
        owner = connection.execute(
            "SELECT p.guest_id FROM lessons l JOIN stages s ON s.id=l.stage_id JOIN learning_paths p ON p.id=s.path_id WHERE l.id=?",
            (lesson_id,),
        ).fetchone()[0]
        row = connection.execute("SELECT root_lesson_id FROM lesson_lineage WHERE lesson_id=?", (lesson_id,)).fetchone()
        root_lesson = row[0] if row else lesson_id
        award(connection, owner, f"correction:{root_lesson}:{block_id}", "mistake_corrected", configured_int("LEARNING_XP_CORRECTION", 10))
