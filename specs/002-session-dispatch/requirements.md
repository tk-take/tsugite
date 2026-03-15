# Requirements: セッション管理・dispatch

## Overview

タスクをClaude Codeセッションとしてtmux上にディスパッチし、セッションのライフサイクル（作成・一覧・終了）を管理する。タスク : セッション = 1 : N の関係で、同一タスクに対して複数回のClaude Code実行を履歴として記録する。

## Related

- 全体設計: `docs/system-design/task-manager-architecture.md` §2.2（sessions テーブル）, §2.4（CLI dispatch/attach）, §3.1（ディスパッチフロー）, §3.2（セッション再開フロー）
- 依存Spec: `specs/001-task-crud/`（タスクCRUD — 実装済み）
- 後続Spec: `specs/003-hooks-integration/`（Hooks連携 — Phase 3）

## User Stories

- ユーザーとして、todoステータスのタスクを選んでClaude Codeセッションをディスパッチし、自律的にコーディングさせたい
- ユーザーとして、実行中のセッションにCLIからアタッチして、Claude Codeの作業状況を確認したり指示を追加したい
- ユーザーとして、タスクのセッション履歴を確認して、過去に何回セッションを実行したかや各セッションの状態を把握したい
- ユーザーとして、過去に完了したタスクを再度ディスパッチして続きの作業をさせたい（セッション再開）

## Functional Requirements

### セッション作成・ディスパッチ

WHEN ユーザーが `POST /tasks/{id}/dispatch` をリクエストした場合、the system SHALL:
1. 対象タスクのMDファイルを読み取る
2. `sessions` テーブルに新規レコードを作成する（UUID、tmux_name、status=running）
3. tmux新規セッションを起動し、環境変数 `TASK_ID` と `SESSION_ID` を注入する
4. tmuxセッション内で `claude` コマンドを対話モードで起動し、MDファイルの内容を初回プロンプトとして送信する
5. `tasks.status` が `todo` の場合は `in_progress` に更新する（既に `in_progress` の場合はそのまま）
6. 作成されたセッション情報を返す

### tmuxセッション名

The system SHALL tmuxセッション名を `{task_id}-{通番}` 形式（例: `task-001-3`）で自動生成する。通番は対象タスクの過去セッション数 + 1 とする。

### 環境変数注入

The system SHALL tmuxセッション起動時に `TASK_ID` と `SESSION_ID` を環境変数として注入する。これらはClaude Code hooksのcommand内（Phase 3）で参照される。

### セッション一覧

WHEN ユーザーが `GET /sessions` をリクエストした場合、the system SHALL 全セッションの一覧（id, task_id, tmux_name, started_at, ended_at, status）を返す。

WHEN ユーザーが `GET /tasks/{id}/sessions` をリクエストした場合、the system SHALL そのタスクに紐づくセッション履歴を返す。

### セッション状態取得

WHEN ユーザーが `GET /sessions/{id}` をリクエストした場合、the system SHALL セッションの詳細情報を返す。

IF 指定IDがDBに存在しない場合、the system SHALL 404 とエラーコード `SESSION_NOT_FOUND` を返す。

### tmuxセッション生存確認

WHEN セッション情報を取得する際、the system SHALL tmuxセッションの実際の生存状態を確認する。

IF DBでは `running` だがtmuxセッションが消失している場合、the system SHALL `sessions.status` を `finished` に自動修復する（`tasks.status` は変更しない）。レスポンスには修復が行われたことを示す情報を含める。

### CLI: task dispatch

WHEN ユーザーが `task dispatch` を実行した場合、the CLI SHALL `GET /tasks?status=todo` と `GET /tasks?status=in_progress` でタスク一覧を取得し、fzfでインタラクティブに選択させ、選択されたタスクに対して `POST /tasks/{id}/dispatch` を呼び出す。

WHEN ユーザーが `task dispatch <task_id>` とタスクIDを直接指定した場合、the CLI SHALL fzf選択をスキップして直接ディスパッチする。

### CLI: task attach

WHEN ユーザーが `task attach <session_id_or_tmux_name>` を実行した場合、the CLI SHALL `tmux attach-session -t <tmux_name>` を実行してtmuxセッションに直接接続する。

IF 指定されたセッションが存在しない場合、the CLI SHALL エラーメッセージを表示する。

### ディスパッチ前提条件

dispatch 可能なタスクステータスは `todo` と `in_progress` に限定する（architecture.md §3.1 準拠）。

IF 対象タスクのステータスが `todo` または `in_progress` 以外（例: `done`）の場合、the system SHALL ディスパッチを拒否し `TASK_NOT_DISPATCHABLE` エラーを返す。

### タスク再開フロー

WHEN ユーザーが `in_progress` のタスクを「再開」する場合、the system SHALL:
1. そのタスクの最新セッションを確認する
2. IF running または suspended なセッションがある場合 → attach（既存セッションに接続）を案内する
3. IF 全セッションが finished またはセッションが存在しない場合 → dispatch（新規セッション作成）を実行する

この判定は `POST /tasks/{id}/dispatch` の内部で行い、running/suspended セッションが存在する場合は `ACTIVE_SESSION_EXISTS` エラー（409）を返し、レスポンスに既存セッションの tmux_name を含める。CLIはこのエラーを受けて attach を案内する。

IF 対象タスクのMDファイルが存在しない場合、the system SHALL ディスパッチを拒否し `MD_FILE_NOT_FOUND` エラーを返す。

IF tmuxが未インストールまたは未起動の場合、the system SHALL `TMUX_COMMAND_FAILED` エラーを返す。

### Claude Code起動コマンド

The system SHALL `claude` コマンドを対話モードで起動する。`--print` フラグ（単発実行）は使用 SHALL NOT。対話モードにより、Claude Codeがセッションを維持し、Phase 3のhooks（Stop / Notification / UserPromptSubmit）による状態管理が機能するようにする。

## Acceptance Criteria

- [ ] `POST /tasks/{id}/dispatch` でtmuxセッションが起動し、Claude Codeが実行される
- [ ] セッションにUUIDが割り当てられ、DBに記録される
- [ ] tmuxセッション名が `task-001-3` 形式で正しく生成される
- [ ] tmuxセッションに `TASK_ID` と `SESSION_ID` 環境変数が注入される
- [ ] ディスパッチ後に `tasks.status` が `in_progress` に更新される（todoからの場合）
- [ ] 既に `in_progress` のタスクをディスパッチした場合、`tasks.status` はそのまま `in_progress`
- [ ] `GET /sessions` で全セッション一覧が返る
- [ ] `GET /tasks/{id}/sessions` でタスク別セッション履歴が返る
- [ ] `GET /sessions/{id}` でセッション詳細が返る
- [ ] tmuxセッション消失時にDBが自動修復される
- [ ] `task dispatch` CLIコマンドでfzf選択 → ディスパッチが動作する
- [ ] `task attach` CLIコマンドでtmuxセッションに接続できる
- [ ] tmux未起動時に適切なエラーメッセージが表示される
- [ ] MDファイル不在時にディスパッチが拒否される
- [ ] `done` ステータスのタスクを dispatch しようとするとエラー `TASK_NOT_DISPATCHABLE` が返る
- [ ] `in_progress` タスクに running/suspended セッションがある場合、dispatch 時に `ACTIVE_SESSION_EXISTS` エラーが返り既存セッション情報が含まれる
- [ ] pytest が全テスト通過する
- [ ] ruff check / ruff format --check がクリーン

## Out of Scope

- Hooks連携（POST /hooks/stop, /hooks/notification, /hooks/user-prompt-submit）— Phase 3 `specs/003-hooks-integration/`
- ブラウザUIからのディスパッチ操作 — Phase 4 `specs/004-frontend-kanban/`
- WebSocketターミナルブリッジ（xterm.js連携）— Phase 5 `specs/005-terminal-bridge/`
- Slack連携 — Phase 6 `specs/006-slack-integration/`
- イベントバスによるリアルタイム通知（Phase 3 でhooksと一緒に導入）
- macOS通知（Phase 3 でhooksと一緒に導入）
