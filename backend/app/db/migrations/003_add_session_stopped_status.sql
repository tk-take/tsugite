-- Add 'stopped' to sessions.status CHECK constraint.
-- SQLite does not support ALTER CHECK, so we recreate the table.

CREATE TABLE sessions_new (
    id         TEXT PRIMARY KEY,
    task_id    TEXT NOT NULL REFERENCES tasks(id),
    tmux_name  TEXT,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at   TEXT,
    status     TEXT NOT NULL DEFAULT 'running'
               CHECK(status IN ('running', 'suspended', 'stopped', 'finished'))
);

INSERT INTO sessions_new (id, task_id, tmux_name, started_at, ended_at, status)
    SELECT id, task_id, tmux_name, started_at, ended_at, status FROM sessions;

DROP TABLE sessions;

ALTER TABLE sessions_new RENAME TO sessions;
