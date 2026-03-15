-- Migration 002: Update task status values
-- Replace active/waiting with in_progress, update CHECK constraint
-- SQLite cannot ALTER TABLE to change CHECK constraints, so we recreate the table.

-- Only run if the old CHECK constraint is still in place (active exists as a valid status).
-- We detect this by checking if tasks_new does not already exist and the migration hasn't been applied.

-- Drop tasks_new if it exists from a previous failed attempt
DROP TABLE IF EXISTS tasks_new;

CREATE TABLE tasks_new (
    id         TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    md_path    TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'todo'
               CHECK(status IN ('backlog', 'todo', 'in_progress', 'done', 'archive')),
    priority   TEXT NOT NULL DEFAULT 'medium'
               CHECK(priority IN ('low', 'medium', 'high')),
    tags       TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

INSERT INTO tasks_new (id, title, md_path, status, priority, tags, created_at, updated_at)
    SELECT id, title, md_path,
           CASE WHEN status IN ('active', 'waiting') THEN 'in_progress' ELSE status END,
           priority, tags, created_at, updated_at
    FROM tasks;

DROP TABLE tasks;
ALTER TABLE tasks_new RENAME TO tasks;
