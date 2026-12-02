CREATE TABLE adaptive_preferences (
    path_id TEXT PRIMARY KEY REFERENCES learning_paths(id),
    pace TEXT NOT NULL CHECK(pace IN ('slow', 'normal', 'fast')),
    minutes_per_day INTEGER NOT NULL CHECK(minutes_per_day BETWEEN 1 AND 1440),
    target_date TEXT,
    updated_at INTEGER NOT NULL DEFAULT(unixepoch())
);
CREATE TABLE adaptive_preference_history (
    id INTEGER PRIMARY KEY,
    path_id TEXT NOT NULL REFERENCES learning_paths(id),
    pace TEXT NOT NULL,
    minutes_per_day INTEGER NOT NULL,
    target_date TEXT,
    changed_at INTEGER NOT NULL DEFAULT(unixepoch())
);
CREATE INDEX adaptive_preferences_history_path ON adaptive_preference_history(path_id, id);
