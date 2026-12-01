CREATE TABLE mistake_retries (
 id INTEGER PRIMARY KEY,
 lesson_id TEXT NOT NULL,
 block_id TEXT NOT NULL,
 request_id TEXT NOT NULL,
 answer_hash TEXT NOT NULL,
 result_json TEXT NOT NULL,
 created_at INTEGER NOT NULL DEFAULT (unixepoch()),
 FOREIGN KEY (lesson_id, block_id) REFERENCES lesson_blocks(lesson_id, block_id),
 UNIQUE(lesson_id, block_id, request_id)
);
CREATE INDEX mistake_retries_by_block ON mistake_retries(lesson_id, block_id, id);
