CREATE TABLE course_runs (
 path_id TEXT PRIMARY KEY NOT NULL REFERENCES learning_paths(id),
 root_path_id TEXT NOT NULL REFERENCES learning_paths(id),
 restarted_from TEXT REFERENCES learning_paths(id),
 request_id TEXT,
 UNIQUE(restarted_from,request_id)
);
CREATE INDEX course_runs_by_root ON course_runs(root_path_id);
CREATE TABLE lesson_lineage (
 lesson_id TEXT PRIMARY KEY NOT NULL REFERENCES lessons(id),
 root_lesson_id TEXT NOT NULL REFERENCES lessons(id)
);
INSERT INTO course_runs(path_id,root_path_id) SELECT id,id FROM learning_paths;
INSERT INTO lesson_lineage(lesson_id,root_lesson_id) SELECT id,id FROM lessons;
