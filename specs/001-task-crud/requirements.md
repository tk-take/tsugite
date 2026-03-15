# Requirements: タスクCRUD

## Overview

タスクの作成・一覧表示・更新・取得をAPI経由で行えるようにする。タスクはMDファイル（Claude Codeへの指示書）とSQLite（状態管理）の両方に記録され、CLIからREST APIを通じて操作する。

## Related

- 全体設計: `docs/system-design/task-manager-architecture.md` §2.2, §2.4, §5
- 依存Spec: `specs/000-project-setup/`（Backend/DB基盤）

## User Stories

- ユーザーとして、タイトルと説明をつけてタスクを作成し、後でClaude Codeに実行させたい
- ユーザーとして、ステータスごとにグループ化されたタスク一覧を見て、backlog/todo/active/waiting/done/archiveの状況を把握したい
- ユーザーとして、タスクのステータスを更新（例: doneにマーク）して、ライフサイクルを管理したい
- ユーザーとして、タスクの詳細（MD本文 + DBメタデータ）を確認して、指示内容や進捗をレビューしたい

## Functional Requirements

### タスク作成

WHEN ユーザーが `POST /tasks` でタイトルとbodyを指定してタスクを作成した場合、the system SHALL:
1. `task-XXX` 形式（例: task-001, task-002）で連番のタスクIDを自動採番する
2. `~/tasks/task-XXX.md` にfrontmatter（id, title, priority, tags, created）とbodyを持つMDファイルを作成する
3. `tasks` テーブルに status=todo でレコードを登録する
4. 作成されたタスクをIDとともに返す

### タスクID採番

The system SHALL `tasks` テーブルの現在の最大番号 + 1 でタスクIDを自動採番する。手動でのID指定 SHALL NOT be allowed。

### タスク一覧

WHEN ユーザーが `GET /tasks` をリクエストした場合、the system SHALL DBメタデータ（id, status, priority, created_at, updated_at）にMDのfrontmatter情報（title, tags）をマージして全タスクを返す。

WHEN `status` クエリパラメータが指定された場合、the system SHALL そのステータスでフィルタする。

### タスク詳細取得

WHEN ユーザーが `GET /tasks/{id}` をリクエストした場合、the system SHALL DBメタデータとMDファイルの全内容（frontmatter + body）をマージして返す。

IF 指定IDがDBに存在しない場合、the system SHALL 404 とエラーコード `TASK_NOT_FOUND` を返す。

IF MDファイルが消失しているがDBレコードが存在する場合、the system SHALL 警告フラグ `md_missing: true` をつけてタスクを返す。

### タスク更新

WHEN ユーザーが `PATCH /tasks/{id}` で status や priority を指定した場合、the system SHALL 該当するDBフィールドと updated_at タイムスタンプを更新する。

The system SHALL status を backlog, todo, active, waiting, done, archive のいずれかとしてバリデーションする。

IF 指定IDが存在しない場合、the system SHALL 404 とエラーコード `TASK_NOT_FOUND` を返す。

### MDファイル構造

The system SHALL frontmatterフィールドとして id, title, priority, tags, created を持つMDファイルを作成する。body セクションにはユーザーが入力した説明文を含める。

frontmatter には status を含めない SHALL NOT（statusはDBのみで管理する）。

### エラーハンドリング基盤

The system SHALL 基底例外クラス `TaskManagerError` とドメイン例外（`TaskNotFound`, `MdFileNotFound`）を定義し、構造化HTTPエラーレスポンス `{"error": "<error_code>", "message": "<メッセージ>"}` に自動変換する。

### CLI: task new

WHEN ユーザーが `task new <title>` を実行した場合（オプション: `--body`, `--priority`, `--tags`）、the CLI SHALL `POST /tasks` を呼び出し、作成されたタスクIDを表示する。

### CLI: task list

WHEN ユーザーが `task list` を実行した場合、the CLI SHALL `GET /tasks` を呼び出し、ステータスごとにグループ化したフォーマットでタスクを表示する。

### CLI: task status

WHEN ユーザーが `task status` を実行した場合、the CLI SHALL `GET /tasks` を呼び出し、ステータスごとの件数サマリーを表示する。

## Acceptance Criteria

- [ ] `POST /tasks` でタスクが作成され、MDファイルとDBレコードの両方が生成される
- [ ] タスクIDが `task-001` 形式で自動採番される
- [ ] `GET /tasks` で全タスク一覧が返る（status filterあり）
- [ ] `GET /tasks/{id}` でタスク詳細（MD body含む）が返る
- [ ] `PATCH /tasks/{id}` でstatus/priorityが更新できる
- [ ] 存在しないタスクIDに対して404が返る
- [ ] MDファイルが消失していてもAPIがクラッシュしない（md_missingフラグ）
- [ ] ドメイン例外が構造化エラーレスポンスに変換される
- [ ] `task new` でCLIからタスク作成できる
- [ ] `task list` でCLIからタスク一覧表示できる
- [ ] pytest が全テスト通過する
- [ ] ruff check / ruff format --check がクリーン

## Out of Scope

- セッション管理・dispatch（Phase 2）
- Hooks連携（Phase 3）
- ブラウザUI（Phase 4）
- Slack連携（Phase 6）
- タスクの削除（運用上不要 — done にして放置）
