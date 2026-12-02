ALTER TABLE answer_events ADD COLUMN answer_json TEXT;
UPDATE answer_events SET answer_json = (
  SELECT j.value FROM attempts a, json_each(a.answers_json) j
  WHERE a.id=answer_events.source_id AND j.key=answer_events.block_id
) WHERE source='lesson';
CREATE TABLE submission_request_keys (
 lesson_id TEXT NOT NULL REFERENCES lessons(id),
 request_id TEXT NOT NULL,
 answer_hash TEXT NOT NULL,
 request_hash TEXT NOT NULL,
 PRIMARY KEY(lesson_id,request_id)
);
