-- Interface choices that follow the learner across devices. A guest has no account name,
-- so the display name lives here too; for an account the account name is used instead.
CREATE TABLE interface_preferences (
    owner_id INTEGER PRIMARY KEY REFERENCES guest_sessions(id),
    display_name TEXT CHECK (display_name IS NULL OR length(display_name) BETWEEN 1 AND 80),
    show_mentor INTEGER NOT NULL DEFAULT 1 CHECK (show_mentor IN (0, 1)),
    reduce_motion INTEGER NOT NULL DEFAULT 0 CHECK (reduce_motion IN (0, 1))
);

CREATE TRIGGER transfer_interface_preferences AFTER UPDATE OF guest_id ON learning_paths
WHEN OLD.guest_id != NEW.guest_id
BEGIN
    INSERT OR IGNORE INTO interface_preferences (owner_id, display_name, show_mentor, reduce_motion)
    SELECT NEW.guest_id, display_name, show_mentor, reduce_motion
    FROM interface_preferences WHERE owner_id = OLD.guest_id;
END;
