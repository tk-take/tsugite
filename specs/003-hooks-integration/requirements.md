# Requirements: Hooks連携

## Overview

Claude Code の Hooks 機能を活用し、セッションのライフサイクルイベント（停止・待機・再開）をバックエンドに自動通知する。これにより、ユーザーが手動でセッション状態を管理する必要がなくなり、Kanban UI（Phase 4）でのリアルタイム状態表示の基盤となる。

## Related

- 全体設計: `docs/system-design/task-manager-architecture.md` §2.3（Hooks連携）, §2.4（イベント配信）, §3.1（ディスパッチフロー ステップ6-9）, §8.4（障害パターン）
- 依存Spec: `specs/002-session-dispatch/`（セッション管理・dispatch — 実装済み）
- 後続Spec: `specs/004-frontend-kanban/`（ブラウザUI基盤 — Phase 4。EventBus を WebSocket 経由で消費）

## User Stories

- ユーザーとして、Claude Codeが応答を完了したとき、セッションが自動的にstoppedになり、確認後にfinishedになってほしい
- ユーザーとして、Claude Codeが権限承認やユーザー入力を待っているとき、macOS通知を受け取って素早く対応したい
- ユーザーとして、Claude Codeに返答を入力したとき、セッションが自動的にrunningに戻ってほしい
- ユーザーとして、ブラウザで各セッションの状態がリアルタイムに更新されるのを見たい（Phase 4 で実現、本Phaseは基盤のみ）

## Functional Requirements

### Hooks Webhookエンドポイント

WHEN Claude Code の Stop hookが発火し `POST /hooks/stop` にリクエストが届いた場合、the system SHALL:
1. リクエストボディから `session_id` を取得する
2. 該当セッションの `sessions.status` を `stopped` に更新する（`ended_at` は設定しない）
3. `tasks.status` は変更 SHALL NOT
4. EventBus に `session_status_changed` イベントを発行する

WHEN Claude Code の Notification hookが発火し `POST /hooks/notification` にリクエストが届いた場合、the system SHALL:
1. リクエストボディから `session_id` を取得する
2. 該当セッションの `sessions.status` を `suspended` に更新する
3. `tasks.status` は変更 SHALL NOT
4. macOS通知を発火する（タスクタイトルとセッション名を含む）
5. EventBus に `session_status_changed` イベントを発行する

WHEN Claude Code の UserPromptSubmit hookが発火し `POST /hooks/user-prompt-submit` にリクエストが届いた場合、the system SHALL:
1. リクエストボディから `session_id` を取得する
2. 該当セッションの `sessions.status` を `running` に更新する
3. `tasks.status` は変更 SHALL NOT
4. EventBus に `session_status_changed` イベントを発行する

### 冪等性・エラーハンドリング

IF hookリクエストの `session_id` に該当するセッションがDBに存在しない場合、the system SHALL リクエストを無視し、200を返す。ログにWARNINGを記録する。

IF hookリクエストで `session_id` が欠落している場合、the system SHALL 422 バリデーションエラーを返す。

IF セッションのstatusが既にリクエストされた遷移先と同じ場合（例: 既にstoppedのセッションにstop hookが届いた場合）、the system SHALL リクエストを無視し、200を返す。これにより冪等性を担保する。

### macOS通知

WHEN セッションが suspended に遷移した場合、the system SHALL macOS通知を発火する。通知には以下を含む:
- タイトル: "tsugite: ユーザー入力待ち"
- 本文: タスクタイトルとtmuxセッション名（例: "task-001 — task-001-3"）

IF macOS通知の発火に失敗した場合（terminal-notifier エラー等）、the system SHALL ログにWARNINGを記録するが、hookの処理自体は正常に完了する。通知の失敗がセッション状態遷移をブロック SHALL NOT。

### EventBus基盤

The system SHALL asyncioベースのin-processイベントバスを提供する。

The system SHALL 以下のイベント型をサポートする:
- `session_status_changed` — セッションのstatus変更を通知

WHEN EventBusにイベントが発行された場合、the system SHALL 全購読者に非同期でイベントを配信する。

WHEN 購読者が存在しない場合でも、イベント発行はエラーにならず正常に完了 SHALL する。

### WebSocket イベント配信エンドポイント

The system SHALL `WS /ws/events` エンドポイントを提供する。

WHEN クライアントが `WS /ws/events` に接続した場合、the system SHALL EventBusを購読し、イベント発生時にJSON形式でクライアントにpushする。

WHEN クライアントが切断した場合、the system SHALL 購読を解除してリソースをクリーンアップする。

### Claude Code Hooks設定

The system SHALL dispatch時に、セッション用の hooks 設定ファイルを生成する。hookコマンドは `curl` で `POST /hooks/*` にイベントを送信する。リクエストボディに `session_id` を含め、これは tmux 環境変数 `SESSION_ID`（Phase 2 で注入済み）から取得する。

The system SHALL hooks設定を `.claude/settings.json` の hooks セクションに配置する。設定はプロジェクトレベル（ワーキングディレクトリ単位）とする。

IF バックエンドがダウンしている状態でhookコマンド（curl）が実行された場合、curly の失敗は Claude Code の動作に影響を与えない SHALL。hookコマンドは `|| true` で失敗を無視する。

## Acceptance Criteria

- [ ] `POST /hooks/stop` でセッションが `stopped` に遷移する（`ended_at` は設定されない）
- [ ] `POST /hooks/notification` でセッションが `suspended` に遷移し、macOS通知が発火する
- [ ] `POST /hooks/user-prompt-submit` でセッションが `running` に遷移する
- [ ] hooks処理で `tasks.status` は変更されない
- [ ] 存在しない `session_id` のhookリクエストは200で無視される（ログにWARNING）
- [ ] 同じ状態への遷移リクエストは冪等に処理される（エラーにならない）
- [ ] macOS通知失敗時もhook処理は正常完了する
- [ ] EventBusにイベントが発行され、`WS /ws/events` でクライアントに配信される
- [ ] `WS /ws/events` の接続・切断がリソースリークを起こさない
- [ ] dispatch時にhooks設定が適切に配置される
- [ ] hookコマンドの `curl` 失敗がClaude Codeの動作をブロックしない
- [ ] pytest が全テスト通過する
- [ ] ruff check / ruff format --check がクリーン

## Out of Scope

- ブラウザUIでの状態表示（Phase 4 `specs/004-frontend-kanban/`）
- SWR + WebSocket によるキャッシュ無効化パターン（Phase 4）
- フロントエンドでのEventBus消費（Phase 4）
- Slack連携（Phase 6 `specs/006-slack-integration/`）
- Claude Code起動待ちのポーリング改善（Phase 2の未決事項として継続）
