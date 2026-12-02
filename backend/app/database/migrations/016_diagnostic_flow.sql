ALTER TABLE learning_paths
    ADD COLUMN diagnostic_level TEXT
    CHECK (diagnostic_level IN ('easy', 'normal', 'hard'));

ALTER TABLE diagnostics ADD COLUMN completion_json TEXT;

CREATE TABLE diagnostic_choices (
    diagnostic_id TEXT PRIMARY KEY NOT NULL REFERENCES diagnostics(id),
    selected_level TEXT NOT NULL CHECK (selected_level IN ('normal', 'easy', 'beginner', 'stay')),
    next_path_id TEXT REFERENCES learning_paths(id)
);
