CREATE INDEX attempts_by_lesson_time ON attempts(lesson_id, created_at, id);
CREATE INDEX stages_by_path ON stages(path_id, position);
CREATE INDEX lessons_by_stage ON lessons(stage_id, position);
