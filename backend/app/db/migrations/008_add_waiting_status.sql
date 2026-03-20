-- Migration 008: Add 'waiting' task status
-- SQLite cannot ALTER CHECK constraints, so recreate the table.

DROP TABLE IF EXISTS tasks_new;

CREATE TABLE tasks_new (
    id         TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    md_path    TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'todo'
               CHECK(status IN ('backlog', 'todo', 'in_progress', 'waiting', 'done', 'archive')),
    priority   TEXT NOT NULL DEFAULT 'medium'
               CHECK(priority IN ('low', 'medium', 'high')),
    tags       TEXT NOT NULL DEFAULT '[]',
    project_id TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

INSERT INTO tasks_new (id, title, md_path, status, priority, tags, project_id, created_at, updated_at)
    SELECT id, title, md_path, status, priority, tags, project_id, created_at, updated_at
    FROM tasks;

DROP TABLE tasks;
ALTER TABLE tasks_new RENAME TO tasks;
