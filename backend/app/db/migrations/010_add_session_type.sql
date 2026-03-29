ALTER TABLE sessions ADD COLUMN session_type TEXT NOT NULL DEFAULT 'task' CHECK(session_type IN ('task', 'create_task', 'free'));
UPDATE sessions SET session_type = 'create_task' WHERE task_id IS NULL;
