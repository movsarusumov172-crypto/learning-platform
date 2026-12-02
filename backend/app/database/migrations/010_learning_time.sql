CREATE TABLE learning_time_events (
 id INTEGER PRIMARY KEY,
 path_id TEXT NOT NULL REFERENCES learning_paths(id),
 request_id TEXT NOT NULL,
 seconds INTEGER NOT NULL CHECK(seconds BETWEEN 1 AND 3600),
 occurred_at INTEGER NOT NULL DEFAULT (unixepoch()),
 UNIQUE(path_id, request_id)
);
CREATE INDEX learning_time_by_path_date ON learning_time_events(path_id, occurred_at);
