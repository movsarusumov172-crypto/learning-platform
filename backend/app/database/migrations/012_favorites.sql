CREATE TABLE favorite_lessons (
 lesson_id TEXT PRIMARY KEY NOT NULL REFERENCES lessons(id),
 created_at INTEGER NOT NULL DEFAULT (unixepoch())
);
