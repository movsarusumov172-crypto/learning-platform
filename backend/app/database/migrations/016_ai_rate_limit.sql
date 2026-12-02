CREATE TABLE ai_rate_events (
 id INTEGER PRIMARY KEY,
 occurred_at REAL NOT NULL
);
CREATE INDEX ai_rate_events_by_time ON ai_rate_events(occurred_at);
