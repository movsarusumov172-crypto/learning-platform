"""Ordered evaluations from all learning flows, recorded in their transaction."""

def record_event(connection, lesson_id, block_id, source, source_id, is_correct, feedback, hint, answer_json=None):
    connection.execute(
        "INSERT INTO answer_events(lesson_id,block_id,source,source_id,is_correct,feedback,hint,created_at,answer_json) "
        "VALUES (?,?,?,?,?,?,?,unixepoch(),?)",
        (lesson_id, block_id, source, source_id, int(is_correct), feedback, hint, answer_json),
    )
