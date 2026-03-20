# Requirements: Claude Code セッション再開（Session Resume）

## Overview

Claude Code の `claude --resume <session-id>` 機能を活用し、過去のセッションのコンテキスト（会話履歴）を引き継いで再開できるようにする。現在の dispatch は毎回新しい Claude Code セッションを起動するため、過去のやり取りが失われる。本機能により、セッション ID を DB に保存し、任意のタイミングで同じ会話コンテキストを再開できる。

## Related

- 全体設計: `docs/system-design/task-manager-architecture.md`
- 依存Spec: `specs/002-session-dispatch/`（セッション dispatch — 実装済み）
- 依存Spec: `specs/003-hooks-integration/`（Hooks連携 — 実装済み）
- 後続: フロントエンドの再開 UI は Phase 4 の追加として含める（小規模変更のため）

## User Stories

- ユーザーとして、stopped/finished になったセッションの Claude Code 会話を再開して、続きの作業をさせたい
- ユーザーとして、前回のセッションで Claude Code がどこまで進めたかのコンテキストを引き継いだ状態で再開したい
- ユーザーとして、タスクビューの左パネルから新規セッション作成と前回セッションからの再開を選べるようにしたい
- ユーザーとして、セッション履歴リストから過去のセッションを再開できるようにしたい
- ユーザーとして、再開できるセッション（Claude Code セッション ID が記録されているもの）を識別できるようにしたい

## Functional Requirements

### Claude Code セッション ID の保存

WHEN セッションが dispatch された場合、the system SHALL Claude Code が生成するセッション ID（UUID）を取得し、`sessions` テーブルの `claude_session_id` カラムに保存する。

IF Claude Code セッション ID の取得に失敗した場合、the system SHALL `claude_session_id` を `NULL` のまま残し、dispatch 自体は正常に完了する（フォールバック）。セッション ID 取得失敗はログに WARNING を出力する。

### セッション ID の取得方法

The system SHALL dispatch 時に `claude -p <initial_prompt> --output-format json` を subprocess で実行し、レスポンスの `session_id` フィールドから Claude Code セッション ID を取得する（2-step approach）。取得した session_id を使って `claude --resume <session_id>` でインタラクティブセッションを tmux 起動する。

### セッション再開 API

WHEN ユーザーが `POST /sessions/{session_id}/resume` をリクエストした場合、the system SHALL:
1. 対象セッションの `claude_session_id` を取得する
2. 対象タスクの状態を検証する（`todo` / `in_progress` のみ再開可能）
3. 既にアクティブなセッション（running/suspended/stopped）が存在しないことを確認する
4. 新しいセッションレコードを DB に作成する（新しい tsugite session ID、新しい tmux_name）
5. 新しい tmux セッションを起動し、`claude --resume <claude_session_id>` で Claude Code を再開する
6. 新しいセッション情報を返す

IF `claude_session_id` が `NULL`（未記録）の場合、the system SHALL `SESSION_NOT_RESUMABLE` エラー（409）を返す。

IF 対象セッションが存在しない場合、the system SHALL `SESSION_NOT_FOUND` エラー（404）を返す。

IF 対象タスクのステータスが `todo` / `in_progress` 以外の場合、the system SHALL `TASK_NOT_DISPATCHABLE` エラー（409）を返す。

IF タスクに既にアクティブなセッションがある場合、the system SHALL `ACTIVE_SESSION_EXISTS` エラー（409）を返す。

### セッションレスポンスへの claude_session_id 追加

The system SHALL セッション情報のレスポンス（`SessionResponse`）に `claude_session_id` フィールド（nullable）を含める。これにより、フロントエンドが再開可能なセッションを識別できる。

### フロントエンド再開 UI

WHEN タスクビューの左パネルに `claude_session_id` が記録された `stopped` または `finished` セッションが存在する場合、the system SHALL 「新規セッション」ボタンに加えて「前回から再開」ボタンを表示する。

WHEN セッション履歴リストに `claude_session_id` が記録された `stopped` または `finished` のセッションが存在する場合、the system SHALL 該当セッション行に「再開」ボタンを表示する。

WHEN ユーザーが「前回から再開」または「再開」ボタンをクリックした場合、the system SHALL `POST /sessions/{session_id}/resume` を呼び出し、新しいセッションを作成して再開する。

### DB マイグレーション

The system SHALL `sessions` テーブルに `claude_session_id TEXT` カラム（nullable）を追加するマイグレーションを実行する。既存のセッションレコードの `claude_session_id` は `NULL` のままとする。

## Acceptance Criteria

- [ ] `sessions` テーブルに `claude_session_id` カラムが追加される
- [ ] dispatch 時に Claude Code セッション ID が自動的に取得・保存される
- [ ] セッション ID 取得失敗時も dispatch は正常に完了する（`claude_session_id` は NULL）
- [ ] `POST /sessions/{session_id}/resume` で Claude Code セッションが再開される
- [ ] 再開時に `claude --resume <claude_session_id>` が使用される
- [ ] 再開時に新しい tsugite セッションレコードが作成される
- [ ] `claude_session_id` が NULL のセッションの再開は `SESSION_NOT_RESUMABLE` エラーが返る
- [ ] `SessionResponse` に `claude_session_id` フィールドが含まれる
- [ ] タスクビュー左パネルに「前回から再開」ボタンが条件付きで表示される
- [ ] セッション履歴リストの各行に「再開」ボタンが条件付きで表示される
- [ ] フロントエンドから再開操作が実行できる
- [ ] 既存のセッションレコードは `claude_session_id` が NULL のまま正常に動作する
- [ ] pytest が全テスト通過する
- [ ] ruff check / ruff format --check がクリーン

## Out of Scope

- CLI の `task resume` コマンド（必要に応じて後続で追加）
- Claude Code Agent SDK 経由のセッション ID 取得（現在は CLI ベース）
- 複数回の resume チェーン（同じ claude_session_id で何度でも resume 可能だが、UI 上の特別な表示は不要）
- セッションファイル（.jsonl）の内容解析・表示
