# Tasks: Claude Code セッション再開（Session Resume）

## Status: Not Started

## 完了条件

- [ ] 全タスクが完了
- [ ] スモークテスト通過（dispatch → セッション ID 保存 → resume で再開）
- [ ] requirements.md の Acceptance Criteria 全チェック

---

## Phase 1: DB・Repository 層

- [ ] Task 1: マイグレーション `005_add_claude_session_id.sql` を作成
  - 詳細: `ALTER TABLE sessions ADD COLUMN claude_session_id TEXT;`
  - 完了条件: マイグレーション適用後、sessions テーブルに claude_session_id カラムが存在する

- [ ] Task 2: `sessions/repository.py` に `update_claude_session_id()` を追加
  - 詳細: session の claude_session_id を更新する関数
  - 完了条件: 単体テスト通過

- [ ] Task 3: `sessions/repository.py` の `insert()` に `claude_session_id` パラメータを追加
  - 詳細: デフォルト `None`、INSERT 文に claude_session_id を含める
  - 完了条件: 既存テストが壊れないこと + 新規テスト通過

## Phase 2: スキーマ変更・セッション ID 取得・dispatch 改修

- [ ] Task 4: `sessions/schemas.py` の `SessionResponse` に `claude_session_id` を追加
  - 詳細: `claude_session_id: str | None = None`
  - 完了条件: 既存の API レスポンスに claude_session_id が含まれる（既存セッションは null）

- [ ] Task 5: `sessions/service.py` に `_fetch_claude_session_id()` を実装
  - 詳細: `claude -p <prompt> --output-format json` を subprocess で実行し、JSON の `session_id` を返す。失敗時は None を返す（フォールバック）
  - 完了条件: 単体テスト通過（subprocess モック: 正常系・returncode!=0・JSON パース失敗）

- [ ] Task 6: `sessions/service.py` の `dispatch()` に 2-step セッション ID 取得と `--resume` 起動を組み込む
  - 詳細: tmux セッション作成後に `_fetch_claude_session_id()` を呼び、取得できた場合は `claude --resume <id>` で起動。失敗時は既存の通常起動にフォールバック
  - 完了条件: 単体テスト通過（正常系 + 取得失敗フォールバック）

## Phase 3: Resume API

- [ ] Task 7: `exceptions.py` に `SessionNotResumable` を追加
  - 詳細: status_code=409, error_code="SESSION_NOT_RESUMABLE"
  - 完了条件: 例外クラスが定義されている

- [ ] Task 8: `sessions/tmux_gateway.py` に `new_session_with_resume()` を追加
  - 詳細: `claude --resume <id> --model sonnet` で起動する tmux セッション作成
  - 完了条件: 単体テスト通過（コマンド組み立て検証）

- [ ] Task 9: `sessions/service.py` に `resume()` を実装
  - 詳細: design.md の resume フローに従い実装
  - 完了条件: 単体テスト通過（正常系 + 全エラーケース）

- [ ] Task 10: `sessions/router.py` に `POST /sessions/{session_id}/resume` を追加
  - 詳細: service.resume() を呼び出すエンドポイント
  - 完了条件: 統合テスト通過

## Phase 4: フロントエンド

- [ ] Task 11: フロントエンドの SessionResponse 型に `claude_session_id` を追加
  - 詳細: TypeScript 型定義の更新
  - 完了条件: 型エラーなし

- [ ] Task 12: タスクビュー左パネルに「前回から再開」ボタンを追加
  - 詳細: claude_session_id が記録された stopped/finished セッションが存在し、アクティブセッションがない場合に「新規セッション」ボタンと並べて表示
  - 完了条件: ボタンクリックで最新の stopped/finished セッションに対して resume API が呼ばれ、成功時にリスト更新

- [ ] Task 13: セッション履歴リストに「再開」ボタンを追加
  - 詳細: claude_session_id が存在し status が stopped/finished のセッション行に表示。アクティブセッションが存在しない場合のみ有効
  - 完了条件: ボタンクリックで resume API が呼ばれ、成功時にリスト更新

---

## 実装順序の依存関係

```
Phase 1 (Task 1-3) → Phase 2 (Task 4-6) → Phase 3 (Task 7-10) → Phase 4 (Task 11-12)
```

- Phase 1 の Task 1-3 は並行実装可能
- Phase 2 の Task 4（スキーマ変更）は Phase 1 完了後すぐ実施（Task 5-6 のレスポンスに必要）
- Phase 2 の Task 5-6 は Task 4 完了後に直列実施（5 → 6）
- Phase 3 の Task 7-8 は並行実装可能（Task 9 はこれらに依存）
- Phase 4 は Phase 2-3 完了後に実施
- Phase 4 の Task 12-13 は並行実装可能

## Notes

（実装中に発生した判断・メモを随時追記）
