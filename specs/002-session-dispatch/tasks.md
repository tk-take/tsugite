# Tasks: セッション管理・dispatch

## Status: Not Started

## 完了条件
- [ ] 全タスクが完了
- [ ] requirements.md の Acceptance Criteria 全チェック

---

## 0. DBマイグレーション + TaskStatus enum 変更
- [ ] `backend/app/db/migrations/002_update_task_status.sql` 作成（tasks テーブル再作成、active/waiting → in_progress 変換）
- [ ] `backend/app/tasks/schemas.py` の `TaskStatus` enum 変更（active/waiting 削除、in_progress 追加）
- [ ] `backend/app/db/database.py` に `002_update_task_status.sql` の実行を追加
- [ ] 既存テスト（tasks 関連）が新しい TaskStatus enum で通ること
- 完了条件: マイグレーション実行後、tasks テーブルの CHECK 制約に `in_progress` が含まれ、既存テストが全通過

## 1. ドメイン例外追加
- [ ] `exceptions.py` に `SessionNotFound`, `TmuxCommandFailed`, `ActiveSessionExists` を追加
- 完了条件: 既存テストが壊れていないこと

## 2. sessions/repository.py
- [ ] `sessions/repository.py` 実装（insert, get_by_id, get_all, get_by_task_id, get_active_by_task, count_by_task, update_status）※モジュールレベル関数
- [ ] `tests/unit/sessions/test_repository.py`
- 完了条件: SQLite in-memory で全CRUD操作のテスト通過

## 3. sessions/tmux_gateway.py
- [ ] `sessions/tmux_gateway.py` 実装（is_available, new_session, send_keys, send_text_via_buffer, has_session, kill_session, list_sessions）
- [ ] `tests/unit/sessions/test_tmux_gateway.py`（subprocess をモック）
- 完了条件: コマンド組み立てロジックのテスト通過

## 4. sessions/schemas.py
- [ ] `sessions/schemas.py` 実装（SessionStatus, SessionResponse）

## 5. sessions/service.py
- [ ] `sessions/service.py` 実装（dispatch, get_session, list_sessions, list_sessions_by_task, _check_tmux_alive, _repair_lost_session）
- [ ] `tests/unit/sessions/test_service.py`
  - 正常 dispatch フロー（todo → in_progress への status 変更を含む）
  - in_progress タスクの dispatch（status そのまま）
  - running/suspended セッション存在時の ActiveSessionExists エラー
  - MD不在時の拒否
  - tmux不可時の拒否
  - tmux起動失敗時のDB補償
  - tmuxセッション消失時の自動修復（sessions.status のみ変更、tasks.status は変更しない）
- 完了条件: Service層テスト全通過

## 6. sessions/router.py + 統合テスト
- [ ] `sessions/router.py` 実装（POST dispatch, GET sessions, GET session, GET task sessions）
- [ ] `main.py` に sessions router 登録
- [ ] `tests/integration/test_session_api.py`
- 完了条件: 統合テスト全通過

## 7. CLI: dispatch / attach
- [ ] `cli/api_client.py` に dispatch_task, get_sessions, get_task_sessions, get_session メソッド追加
- [ ] `cli/commands/dispatch.py` 実装（fzf選択 + dispatch）
  - todo + in_progress の両方を対象にfzf選択
  - `ACTIVE_SESSION_EXISTS` エラー時は attach を案内
- [ ] `cli/commands/attach.py` 実装（tmux attach）
- [ ] `cli/main.py` にコマンド登録
- 完了条件: 手動スモークテストで動作確認

## 8. claude 終了時の自動セッションクリーンアップ（追加タスク）
- [ ] `tmux_gateway.py` の `new_session` でラップコマンドを使用
  - `tmux new-session -d -s {name} "claude; tmux kill-session -t {name}"`
  - claude 終了（`/exit` 含む）と同時に tmux セッションも自動終了
- [ ] `POST /sessions/{session_id}/finish` エンドポイント追加
  - tmux kill-session（セッションが生きていれば）+ DB status を `finished` に更新
  - UI・CLIから手動終了するためのAPI
- [ ] `cli/api_client.py` に `finish_session` メソッド追加
- [ ] `cli/commands/finish.py` 実装（セッション選択 + finish API 呼び出し）
- [ ] `cli/main.py` にコマンド登録
- 完了条件: `claude /exit` でtmuxセッションが自動消滅すること、CLIからも手動終了できること

---

## 依存関係

- タスク 0（マイグレーション + TaskStatus enum）→ タスク 5（service）に必要（dispatch が in_progress を使うため）
- タスク 1（例外）→ タスク 2, 3, 4, 5 に必要
- タスク 2（repository）→ タスク 5（service）に必要
- タスク 3（tmux_gateway）→ タスク 5（service）に必要
- タスク 4（schemas）→ タスク 5（service）, タスク 6（router）に必要
- タスク 5（service）→ タスク 6（router）に必要
- タスク 6（router）→ タスク 7（CLI）に必要（APIが先に動くこと）

並行可能:
- タスク 0 + 1 + 4 は同時着手可能
- タスク 2 + 3 は同時着手可能（タスク 1 完了後）

---

## Notes

[実装中に発生した判断・メモを随時追記]
