CREATE TABLE IF NOT EXISTS tasks (
    id         TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    md_path    TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'todo'
               CHECK(status IN ('backlog', 'todo', 'active', 'waiting', 'done', 'archive')),
    priority   TEXT NOT NULL DEFAULT 'medium'
               CHECK(priority IN ('low', 'medium', 'high')),
    tags       TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    id         TEXT PRIMARY KEY,
    task_id    TEXT NOT NULL REFERENCES tasks(id),
    tmux_name  TEXT,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at   TEXT,
    status     TEXT NOT NULL DEFAULT 'running'
               CHECK(status IN ('running', 'suspended', 'finished'))
);

CREATE TABLE IF NOT EXISTS slack_events (
    id          TEXT PRIMARY KEY,
    task_id     TEXT REFERENCES tasks(id),
    channel     TEXT NOT NULL,
    message     TEXT NOT NULL,
    received_at TEXT NOT NULL DEFAULT (datetime('now'))
);
