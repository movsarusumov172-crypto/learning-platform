CREATE TABLE learning_profiles (
 owner_id INTEGER PRIMARY KEY REFERENCES guest_sessions(id),
 daily_goal INTEGER NOT NULL CHECK(daily_goal BETWEEN 1 AND 20)
);
CREATE TRIGGER transfer_learning_profile AFTER UPDATE OF guest_id ON learning_paths
WHEN OLD.guest_id != NEW.guest_id
BEGIN
 INSERT OR IGNORE INTO learning_profiles(owner_id,daily_goal)
 SELECT NEW.guest_id,daily_goal FROM learning_profiles WHERE owner_id=OLD.guest_id;
END;
