CREATE TABLE diagnostics (
    id TEXT PRIMARY KEY,
    path_id TEXT NOT NULL REFERENCES learning_paths(id),
    level TEXT NOT NULL CHECK(level IN ('easy', 'normal', 'hard')),
    lesson_number INTEGER NOT NULL CHECK(lesson_number BETWEEN 1 AND 3),
    blocks_json TEXT NOT NULL,
    assessments_json TEXT NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0, 1)),
    UNIQUE(path_id, level, lesson_number)
);
CREATE TABLE diagnostic_attempts (
    id INTEGER PRIMARY KEY,
    diagnostic_id TEXT NOT NULL REFERENCES diagnostics(id),
    fingerprint TEXT NOT NULL,
    result_json TEXT NOT NULL,
    UNIQUE(diagnostic_id, fingerprint)
);
