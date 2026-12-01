CREATE TABLE guest_sessions (
    id INTEGER PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at INTEGER NOT NULL
);

CREATE TABLE learning_paths (
    id TEXT PRIMARY KEY NOT NULL,
    guest_id INTEGER NOT NULL REFERENCES guest_sessions(id),
    title TEXT NOT NULL,
    topic TEXT NOT NULL,
    current_level TEXT NOT NULL CHECK (current_level IN ('beginner', 'intermediate', 'advanced')),
    learning_goal TEXT NOT NULL
);

CREATE TABLE stages (
    id TEXT PRIMARY KEY NOT NULL,
    path_id TEXT NOT NULL REFERENCES learning_paths(id),
    position INTEGER NOT NULL,
    title TEXT NOT NULL,
    UNIQUE (path_id, position)
);

CREATE TABLE lessons (
    id TEXT PRIMARY KEY NOT NULL,
    stage_id TEXT NOT NULL REFERENCES stages(id),
    position INTEGER NOT NULL,
    title TEXT NOT NULL,
    UNIQUE (stage_id, position)
);

CREATE TABLE lesson_blocks (
    lesson_id TEXT NOT NULL REFERENCES lessons(id),
    block_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    public_json TEXT NOT NULL,
    PRIMARY KEY (lesson_id, block_id),
    UNIQUE (lesson_id, position)
);

CREATE TABLE assessment_records (
    lesson_id TEXT NOT NULL,
    block_id TEXT NOT NULL,
    private_json TEXT NOT NULL,
    PRIMARY KEY (lesson_id, block_id),
    FOREIGN KEY (lesson_id, block_id) REFERENCES lesson_blocks(lesson_id, block_id)
);

CREATE TABLE lesson_progress (
    lesson_id TEXT PRIMARY KEY NOT NULL REFERENCES lessons(id),
    status TEXT NOT NULL CHECK (status IN ('locked', 'available', 'in_progress', 'submitted', 'completed'))
);

CREATE TABLE attempts (
    id INTEGER PRIMARY KEY,
    lesson_id TEXT NOT NULL REFERENCES lessons(id),
    request_hash TEXT NOT NULL,
    answers_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at INTEGER NOT NULL DEFAULT (unixepoch()),
    UNIQUE (lesson_id, request_hash)
);
