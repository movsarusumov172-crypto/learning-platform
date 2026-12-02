ALTER TABLE learning_paths ADD COLUMN lifecycle TEXT NOT NULL DEFAULT 'active'
    CHECK(lifecycle IN ('active', 'archived', 'deleted'));
CREATE INDEX learning_paths_by_owner_lifecycle ON learning_paths(guest_id, lifecycle);
