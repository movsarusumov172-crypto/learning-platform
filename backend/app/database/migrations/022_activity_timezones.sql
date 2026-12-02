CREATE TABLE user_timezones (
 owner_id INTEGER PRIMARY KEY REFERENCES guest_sessions(id),
 timezone TEXT NOT NULL,
 changed_at INTEGER NOT NULL
);
CREATE TABLE learning_activity_events (
 id INTEGER PRIMARY KEY,
 owner_id INTEGER NOT NULL REFERENCES guest_sessions(id),
 source TEXT NOT NULL,
 event_key TEXT NOT NULL,
 occurred_at INTEGER NOT NULL,
 local_day TEXT NOT NULL,
 UNIQUE(owner_id,source,event_key)
);
CREATE INDEX activity_events_by_owner_day ON learning_activity_events(owner_id,local_day,occurred_at);
INSERT OR IGNORE INTO learning_activity_events(owner_id,source,event_key,occurred_at,local_day)
SELECT owner_id,'lesson',event_key,created_at,date(created_at,'unixepoch') FROM xp_events WHERE reason IN ('legacy_lesson','lesson_completed');
INSERT OR IGNORE INTO learning_activity_events(owner_id,source,event_key,occurred_at,local_day)
SELECT p.guest_id,e.source,CAST(e.id AS TEXT),e.created_at,date(e.created_at,'unixepoch')
FROM answer_events e JOIN lessons l ON l.id=e.lesson_id JOIN stages s ON s.id=l.stage_id JOIN learning_paths p ON p.id=s.path_id
WHERE e.source='review' OR (e.source='mistake' AND e.is_correct=1 AND EXISTS
 (SELECT 1 FROM answer_events prior WHERE prior.lesson_id=e.lesson_id AND prior.block_id=e.block_id AND prior.id<e.id AND prior.is_correct=0));
