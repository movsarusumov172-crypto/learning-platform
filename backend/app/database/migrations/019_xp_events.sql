CREATE TABLE xp_events (
 id INTEGER PRIMARY KEY,
 owner_id INTEGER NOT NULL REFERENCES guest_sessions(id),
 event_key TEXT NOT NULL,
 reason TEXT NOT NULL,
 amount INTEGER NOT NULL CHECK(amount>=0),
 created_at INTEGER NOT NULL,
 UNIQUE(owner_id,event_key)
);
CREATE INDEX xp_events_by_owner ON xp_events(owner_id,id);
CREATE TABLE level_history (
 owner_id INTEGER NOT NULL REFERENCES guest_sessions(id),
 level INTEGER NOT NULL CHECK(level>=2),
 achieved_at INTEGER NOT NULL,
 PRIMARY KEY(owner_id,level)
);
INSERT INTO xp_events(owner_id,event_key,reason,amount,created_at)
SELECT p.guest_id,'lesson:'||l.id,'legacy_lesson',10,
       coalesce((SELECT MIN(a.created_at) FROM attempts a WHERE a.lesson_id=l.id AND json_extract(a.result_json,'$.status')='completed'),unixepoch())
FROM lessons l JOIN stages s ON s.id=l.stage_id JOIN learning_paths p ON p.id=s.path_id
JOIN lesson_progress lp ON lp.lesson_id=l.id WHERE lp.status='completed';
