CREATE TABLE answer_events (
 id INTEGER PRIMARY KEY,
 lesson_id TEXT NOT NULL,
 block_id TEXT NOT NULL,
 source TEXT NOT NULL CHECK(source IN ('lesson','mistake','review')),
 source_id INTEGER NOT NULL,
 is_correct INTEGER NOT NULL CHECK(is_correct IN (0,1)),
 feedback TEXT NOT NULL,
 hint TEXT,
 created_at INTEGER NOT NULL,
 FOREIGN KEY(lesson_id,block_id) REFERENCES lesson_blocks(lesson_id,block_id),
 UNIQUE(source,source_id,block_id)
);
CREATE INDEX answer_events_latest ON answer_events(lesson_id,block_id,id DESC);
INSERT INTO answer_events(lesson_id,block_id,source,source_id,is_correct,feedback,hint,created_at)
SELECT lesson_id,block_id,source,source_id,is_correct,feedback,hint,created_at FROM (
 SELECT a.lesson_id, json_extract(j.value,'$.block_id') AS block_id, 'lesson' AS source, a.id AS source_id,
 json_extract(j.value,'$.is_correct') AS is_correct, json_extract(j.value,'$.feedback') AS feedback,
 json_extract(j.value,'$.hint') AS hint, a.created_at AS created_at, 0 AS rank
 FROM attempts a, json_each(a.result_json,'$.results') j
 UNION ALL
 SELECT m.lesson_id,m.block_id,'mistake',m.id,json_extract(m.result_json,'$.is_correct'),
 json_extract(m.result_json,'$.feedback'),json_extract(m.result_json,'$.hint'),m.created_at,1
 FROM mistake_retries m
 UNION ALL
 SELECT r.lesson_id,r.block_id,'review',r.id,json_extract(r.result_json,'$.is_correct'),
 json_extract(r.result_json,'$.feedback'),json_extract(r.result_json,'$.hint'),r.created_at,2
 FROM review_attempts r
) ORDER BY created_at,rank,source_id,block_id;
