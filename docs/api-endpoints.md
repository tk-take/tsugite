# API エンドポイント一覧

## Health

| メソッド | パス | 概要 |
|---------|------|------|
| GET | `/health` | ヘルスチェック |

## Tasks

| メソッド | パス | 概要 |
|---------|------|------|
| POST | `/tasks` | タスク作成 |
| GET | `/tasks` | タスク一覧取得（`?status=` でフィルタ可） |
| GET | `/tasks/{task_id}` | タスク詳細取得 |
| PATCH | `/tasks/{task_id}` | タスク更新 |

## Sessions

| メソッド | パス | 概要 |
|---------|------|------|
| POST | `/tasks/{task_id}/dispatch` | タスクにClaude Codeセッションをディスパッチ |
| POST | `/sessions/{session_id}/finish` | セッション終了 |
| POST | `/sessions/{session_id}/resume` | セッション再開 |
| POST | `/sessions/create-task` | タスク作成用セッションを開始 |
| POST | `/sessions/{session_id}/update-meta` | セッションメタ情報更新 |
| GET | `/sessions/active-task-creation` | アクティブなタスク作成セッション取得 |
| GET | `/sessions` | セッション一覧取得（`?status=` でフィルタ可） |
| GET | `/sessions/{session_id}` | セッション詳細取得 |
| GET | `/tasks/{task_id}/sessions` | タスクに紐づくセッション一覧取得 |

## Hooks

| メソッド | パス | 概要 |
|---------|------|------|
| POST | `/hooks/stop` | Claude Code停止フック |
| POST | `/hooks/notification` | Claude Code通知フック（suspended） |
| POST | `/hooks/user-prompt-submit` | ユーザープロンプト送信フック（running） |
| POST | `/hooks/task-created` | タスク作成完了フック |

## Files

| メソッド | パス | 概要 |
|---------|------|------|
| GET | `/files/` | taskbase内ファイル取得（`?path=` で相対パス指定） |

## Projects

| メソッド | パス | 概要 |
|---------|------|------|
| GET | `/projects` | プロジェクト一覧取得 |

## WebSocket

| パス | 概要 |
|------|------|
| `/ws/events` | イベントバスのリアルタイム配信（タスク・セッション状態変更等） |
| `/ws/terminal/{session_id}` | ターミナルI/Oリレー（xterm.js ↔ tmux） |
