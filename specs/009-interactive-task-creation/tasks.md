# Tasks: インタラクティブタスク作成

## Status Legend

- [ ] 未着手
- [~] 進行中
- [x] 完了

---

## Phase 1: データモデル・バックエンド基盤

- [x] Task 1: プロジェクト管理（MDファイル方式）
  - `taskbase/projects/_projects.md` のYAML読み取り + `GET /projects` エンドポイント
  - `backend/app/projects/` に router.py, service.py, schemas.py を作成
  - 完了条件: GET /projects がプロジェクト一覧を返す。ファイルがなければ空配列
- [x] Task 2: タスクテーブルに project_id カラム追加（マイグレーション 006_add_task_project.sql）
  - FK制約なし（プロジェクトはDB管理ではないため）
  - 完了条件: tasks.project_id が追加される
- [x] Task 3: sessions.task_id を NULL 許容にする（マイグレーション 007_nullable_session_task_id.sql）
  - テーブル再作成方式（SQLite は ALTER COLUMN 非対応）
  - 008-session-resume の claude_session_id カラムも含めて再作成
  - 完了条件: task_id = NULL でセッションを insert できる
- [x] Task 4: タスク schemas/repository/service に project_id 対応追加
  - TaskCreate, TaskUpdate, TaskSummary に project_id フィールド追加
  - 作成時に `_projects.md` のIDと照合して検証
  - 完了条件: POST/PATCH /tasks で project_id を指定・変更できる
- [x] Task 5: md_store に project フィールド追加
  - frontmatter に project を含める
  - 完了条件: MDファイルに project が記録される
- [x] Task 6: 単体テスト・統合テスト
  - 完了条件: プロジェクト一覧取得 + タスク project_id のテストが通る

## Phase 2: タスク作成セッション（バックエンド）

- [x] Task 7: tmux_gateway に set_environment() 追加
  - 完了条件: 実行中の tmux セッションの環境変数を更新できる
- [x] Task 8: POST /sessions/create-task エンドポイント実装
  - task_id=NULL、claude --session-id 付き、環境変数設定、/project:task-creator 送信
  - 完了条件: タスク作成セッションが起動し、Claude Code が task-creator スキルで動作する
- [x] Task 9: POST /sessions/{id}/update-meta エンドポイント実装
  - tmux 環境変数更新 + Claude Code へのメッセージ送信
  - 完了条件: UI上のメタデータ変更がセッションに反映される
- [x] Task 10: POST /hooks/task-created エンドポイント実装
  - セッションの task_id 更新 + WebSocket イベント発火
  - 完了条件: task_created イベントがフロントエンドに届く
- [x] Task 11: SessionResponse.task_id を Optional に変更
  - 既存コードへの影響を確認・修正
  - 完了条件: task_id=NULL のセッションが正常にレスポンスされる
- [x] Task 12: 単体テスト・統合テスト
  - 完了条件: 新エンドポイントのテストが通る

## Phase 3: スキル

- [x] Task 13: taskbase/.claude/skills/task-creator.md 作成
  - セキュリティ制約（localhost のみ）、ヒアリング手順、API呼び出し形式、完了通知
  - 完了条件: スキルファイルが配置され、design.md の仕様に合致する

## Phase 4: フロントエンド

- [x] Task 14: useProjects フック実装
  - SWR で GET /projects を取得
  - 完了条件: プロジェクト一覧が取得できる
- [x] Task 15: 型定義追加（Project, TaskSummary.project_id）
  - 完了条件: types.ts に Project インターフェースと project_id が追加される
- [x] Task 16: InteractiveCreate コンポーネント実装
  - 優先度選択、プロジェクト選択（ドロップダウン + 「なし」オプション）、xterm 端末、キャンセルボタン
  - 完了条件: AI と対話しながらタスクを作成できる
- [x] Task 17: CreateView に「AI対話」タブ追加
  - 完了条件: 3つ目のタブとして InteractiveCreate が表示される
- [x] Task 18: task_created イベント受信で選択オーバーレイ表示
  - 完了条件: タスク作成完了後に選択UIが表示される
- [x] Task 19: 「作成のみ」選択フロー（finish → タスク詳細遷移）
  - 完了条件: セッション終了しタスク詳細画面に遷移する
- [x] Task 20: 「作成+セッション起動」選択フロー（finish → dispatch → タスク詳細遷移）
  - dispatch は通常の --session-id 付き2-stepフロー
  - 完了条件: dispatch が実行されターミナル付きのタスク詳細画面に遷移する

## Phase 5: 結合テスト・調整

- [ ] Task 21: E2E フロー確認（UI → セッション起動 → AI対話 → タスク作成 → 選択 → 遷移）
  - 完了条件: 「作成のみ」「作成+セッション起動」両方のフローが問題なく動作する
- [ ] Task 22: 既存タスク作成（QuickCreate/DetailCreate）の動作確認
  - 完了条件: 既存機能が壊れていない

---

## Notes

- 008-session-resume（claude_session_id 追加）が先にマージされている必要がある
- PyYAML を backend の依存に追加する必要がある（`_projects.md` 読み取りのため） → 追加済み
- 2026-03-20: レビューで4件のバグを発見・修正:
  1. tmux_name衝突リスク: count → max_task_creation_number に変更
  2. project_id解除不可: exclude_none → exclude_unset に変更
  3. stop hookのtask_id=NULL処理: null チェック追加
  4. resume()のtask_id=NULL処理: 早期拒否を追加
- 2026-03-20: task-creator.md を taskbase/.claude/skills/ に配置（Claude Code起動先から相対パスで参照可能にするため）
