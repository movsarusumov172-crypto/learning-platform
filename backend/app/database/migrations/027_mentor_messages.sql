-- The mentor conversation is kept so the learner can return to it on any device and the
-- mentor can answer follow-up questions in context.
CREATE TABLE mentor_messages (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES guest_sessions(id),
    path_id TEXT REFERENCES learning_paths(id),
    role TEXT NOT NULL CHECK (role IN ('learner', 'mentor')),
    text TEXT NOT NULL,
    created_at INTEGER NOT NULL DEFAULT (unixepoch())
);
CREATE INDEX mentor_messages_by_owner ON mentor_messages(owner_id, path_id, id);

-- When a second guest's courses are merged into an account, its conversation moves with them.
CREATE TRIGGER transfer_mentor_messages AFTER UPDATE OF guest_id ON learning_paths
WHEN OLD.guest_id != NEW.guest_id
BEGIN
    UPDATE mentor_messages SET owner_id = NEW.guest_id WHERE owner_id = OLD.guest_id;
END;
