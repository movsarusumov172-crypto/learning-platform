CREATE TABLE favorite_blocks (
 lesson_id TEXT NOT NULL,
 block_id TEXT NOT NULL,
 created_at INTEGER NOT NULL DEFAULT (unixepoch()),
 PRIMARY KEY(lesson_id,block_id),
 FOREIGN KEY(lesson_id,block_id) REFERENCES lesson_blocks(lesson_id,block_id)
);
CREATE INDEX favorite_blocks_by_created ON favorite_blocks(created_at,lesson_id);
