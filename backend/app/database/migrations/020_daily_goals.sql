CREATE TABLE learning_goals (
 owner_id INTEGER PRIMARY KEY REFERENCES guest_sessions(id),
 goal_type TEXT NOT NULL CHECK(goal_type IN ('lessons','minutes')),
 target INTEGER NOT NULL CHECK(target>=1)
);
CREATE TABLE goal_history (
 id INTEGER PRIMARY KEY,
 owner_id INTEGER NOT NULL REFERENCES guest_sessions(id),
 goal_type TEXT NOT NULL CHECK(goal_type IN ('lessons','minutes')),
 target INTEGER NOT NULL,
 created_at INTEGER NOT NULL DEFAULT(unixepoch())
);
CREATE INDEX goal_history_owner ON goal_history(owner_id,id);
CREATE TABLE goal_completions (
 owner_id INTEGER NOT NULL REFERENCES guest_sessions(id),
 day TEXT NOT NULL,
 goal_type TEXT NOT NULL,
 target INTEGER NOT NULL,
 achieved_at INTEGER NOT NULL DEFAULT(unixepoch()),
 PRIMARY KEY(owner_id,day)
);
INSERT INTO learning_goals(owner_id,goal_type,target) SELECT owner_id,'lessons',daily_goal FROM learning_profiles;
INSERT INTO goal_history(owner_id,goal_type,target) SELECT owner_id,'lessons',daily_goal FROM learning_profiles;
