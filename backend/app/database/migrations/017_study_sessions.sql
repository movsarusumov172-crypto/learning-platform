CREATE TABLE study_sessions (
 id TEXT PRIMARY KEY,
 owner_id INTEGER NOT NULL REFERENCES guest_sessions(id),
 path_id TEXT NOT NULL REFERENCES learning_paths(id),
 request_id TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('running','paused','finished')),
 started_at INTEGER NOT NULL,
 last_seen_at INTEGER NOT NULL,
 ended_at INTEGER,
 UNIQUE(path_id,request_id)
);
CREATE UNIQUE INDEX one_running_study_session ON study_sessions(owner_id) WHERE status='running';
CREATE INDEX study_sessions_by_path ON study_sessions(path_id,started_at);
CREATE TABLE study_segments (
 id INTEGER PRIMARY KEY,
 session_id TEXT NOT NULL REFERENCES study_sessions(id),
 started_at INTEGER NOT NULL,
 ended_at INTEGER NOT NULL CHECK(ended_at>=started_at)
);
CREATE INDEX study_segments_by_session ON study_segments(session_id,started_at);
CREATE TRIGGER transfer_study_sessions AFTER UPDATE OF guest_id ON learning_paths
WHEN OLD.guest_id != NEW.guest_id
BEGIN
 UPDATE study_sessions SET status='finished',ended_at=last_seen_at
 WHERE path_id=NEW.id AND status='running'
 AND EXISTS(SELECT 1 FROM study_sessions WHERE owner_id=NEW.guest_id AND status='running');
 UPDATE study_sessions SET owner_id=NEW.guest_id WHERE path_id=NEW.id;
END;
