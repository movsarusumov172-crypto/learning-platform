CREATE TABLE review_items (
 lesson_id TEXT NOT NULL,
 block_id TEXT NOT NULL,
 stage INTEGER NOT NULL DEFAULT 0 CHECK(stage >= 0),
 due_at INTEGER NOT NULL,
 PRIMARY KEY(lesson_id, block_id),
 FOREIGN KEY(lesson_id, block_id) REFERENCES lesson_blocks(lesson_id, block_id)
);
CREATE INDEX review_items_due ON review_items(due_at, lesson_id);
CREATE TABLE review_attempts (
 id INTEGER PRIMARY KEY,
 lesson_id TEXT NOT NULL,
 block_id TEXT NOT NULL,
 request_id TEXT NOT NULL,
 answer_hash TEXT NOT NULL,
 result_json TEXT NOT NULL,
 created_at INTEGER NOT NULL DEFAULT(unixepoch()),
 FOREIGN KEY(lesson_id,block_id) REFERENCES review_items(lesson_id,block_id),
 UNIQUE(lesson_id,block_id,request_id)
);
INSERT INTO review_items (lesson_id, block_id, stage, due_at)
SELECT b.lesson_id, b.block_id, 0, unixepoch()
FROM lesson_blocks b
JOIN assessment_records r ON r.lesson_id = b.lesson_id AND r.block_id = b.block_id
WHERE EXISTS (SELECT 1 FROM attempts a WHERE a.lesson_id = b.lesson_id);
