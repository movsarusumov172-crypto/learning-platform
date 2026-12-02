-- AI courses take longer to generate than the web proxy waits, so the path is saved first
-- and filled in the background. Existing paths are already complete.
ALTER TABLE learning_paths ADD COLUMN generation_status TEXT NOT NULL DEFAULT 'ready'
    CHECK (generation_status IN ('generating', 'ready', 'failed'));

-- How many lessons the map reveals at a time; NULL shows the whole course.
ALTER TABLE learning_paths ADD COLUMN lesson_window INTEGER CHECK (lesson_window > 0);
