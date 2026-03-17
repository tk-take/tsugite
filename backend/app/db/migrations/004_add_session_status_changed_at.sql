ALTER TABLE sessions ADD COLUMN status_changed_at TEXT;
UPDATE sessions SET status_changed_at = started_at WHERE status_changed_at IS NULL;
