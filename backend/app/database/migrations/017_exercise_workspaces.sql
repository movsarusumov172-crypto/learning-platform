CREATE TABLE exercise_workspaces (
    id INTEGER PRIMARY KEY,
    lesson_id TEXT REFERENCES lessons(id),
    diagnostic_id TEXT REFERENCES diagnostics(id),
    block_id TEXT NOT NULL,
    config_json TEXT NOT NULL,
    CHECK ((lesson_id IS NULL) != (diagnostic_id IS NULL)),
    UNIQUE (lesson_id, block_id),
    UNIQUE (diagnostic_id, block_id)
);

CREATE TABLE exercise_attempts (
    id INTEGER PRIMARY KEY,
    lesson_id TEXT REFERENCES lessons(id),
    diagnostic_id TEXT REFERENCES diagnostics(id),
    block_id TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    answer_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    CHECK ((lesson_id IS NULL) != (diagnostic_id IS NULL)),
    UNIQUE (lesson_id, block_id, fingerprint),
    UNIQUE (diagnostic_id, block_id, fingerprint)
);
