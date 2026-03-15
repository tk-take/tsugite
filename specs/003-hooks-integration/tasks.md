# Tasks: Hooks連携

## Status: Completed

## 完了条件
- [x] 全タスクが完了
- [x] requirements.md の Acceptance Criteria 全チェック

---

## 1. EventBus基盤
- [x] `app/event_bus.py` 実装（Event, SessionStatusChanged, EventBus クラス）
- [x] `tests/unit/test_event_bus.py`
  - 購読者へのイベント配信
  - 購読者なしでのイベント発行（エラーにならない）
  - 購読解除後にイベントが届かない
- 完了条件: EventBus の Pub/Sub テスト全通過

## 2. Hooks schemas + notifier
- [x] `app/hooks/__init__.py`
- [x] `app/hooks/schemas.py` 実装（HookRequest, HookResponse）
- [x] `app/hooks/notifier.py` 実装（send_macos_notification）
- [x] `tests/unit/hooks/test_notifier.py`（subprocess モック）
  - 正常系
  - terminal-notifier 失敗時のWARNINGログ
- 完了条件: notifier テスト全通過

## 3. Hooks router
- [x] `app/hooks/router.py` 実装（POST /hooks/stop, /hooks/notification, /hooks/user-prompt-submit + _process_hook ヘルパー）
- [x] `app/main.py` に hooks router 登録
- [x] `tests/unit/hooks/test_router.py`
  - 正常系: 各hookでの status 遷移
  - セッション未発見時の無視（200返却）
  - 冪等性テスト
  - EventBus イベント発行確認
  - notification hook での通知呼び出し確認
- 完了条件: hooks router テスト全通過

## 4. WebSocket /ws/events
- [x] `app/events/__init__.py`
- [x] `app/events/ws_handler.py` 実装
- [x] `app/main.py` に WS /ws/events 登録
- 完了条件: 手動テストで WebSocket 接続 → EventBus イベント受信を確認

## 5. Claude Code hooks 設定生成
- [x] `app/sessions/hooks_config.py` 実装（ensure_hooks_config）
- [x] `app/main.py` の lifespan で `ensure_hooks_config()` を呼び出す
- 完了条件: サーバー起動時に `.claude/settings.json` の hooks セクションが正しく設定される

## 6. 統合テスト
- [x] `tests/integration/test_hook_api.py`
  - POST /hooks/stop → sessions.status が finished に更新
  - POST /hooks/notification → sessions.status が suspended に更新
  - POST /hooks/user-prompt-submit → sessions.status が running に更新
  - 存在しないセッションへの hook → 200
- 完了条件: 統合テスト全通過、ruff check / ruff format --check クリーン

---

## 依存関係

- タスク 1（EventBus）→ タスク 3（hooks router）, タスク 4（WebSocket）に必要
- タスク 2（schemas + notifier）→ タスク 3（hooks router）に必要
- タスク 3（hooks router）→ タスク 6（統合テスト）に必要
- タスク 4（WebSocket）→ タスク 6（統合テスト）に必要
- タスク 5（hooks設定生成）は独立して着手可能

並行可能:
- タスク 1 + 2 + 5 は同時着手可能
- タスク 3 + 4 は同時着手可能（タスク 1, 2 完了後）

---

## Notes

[実装中に発生した判断・メモを随時追記]
- 2026-03-15: Phase 3 実装完了（全122テスト通過）
- 2026-03-15: 通知方式を osascript から terminal-notifier に変更（音付き）
- 2026-03-15: hooks_config にセキュリティバリデーション（ホワイトリスト方式）を追加
