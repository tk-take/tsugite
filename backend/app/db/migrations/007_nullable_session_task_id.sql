-- sessions.task_id は NOT NULL 制約あり（003_add_session_stopped_status.sql で定義）
-- SQLite は ALTER COLUMN 非対応のため、テーブル再作成が必要
-- 注: 008-session-resume で追加される claude_session_id カラムも含めて再作成する

CREATE TABLE sessions_new (
    id                TEXT PRIMARY KEY,
    task_id           TEXT REFERENCES tasks(id),  -- NOT NULL を除去
    tmux_name         TEXT,
    started_at        TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at          TEXT,
    status            TEXT NOT NULL DEFAULT 'running'
                      CHECK(status IN ('running', 'suspended', 'stopped', 'finished')),
    status_changed_at TEXT,
    claude_session_id TEXT
);

INSERT INTO sessions_new (id, task_id, tmux_name, started_at, ended_at, status, status_changed_at, claude_session_id)
    SELECT id, task_id, tmux_name, started_at, ended_at, status, status_changed_at, claude_session_id
    FROM sessions;

DROP TABLE sessions;

ALTER TABLE sessions_new RENAME TO sessions;
