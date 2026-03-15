# Tasks: タスクCRUD

## Status: Done

## 完了条件
- [x] 全タスクが完了
- [x] requirements.md の Acceptance Criteria 全チェック

---

## 1. DB層
- [x] `001_init.sql` マイグレーション作成（tasks, sessions, slack_events テーブル。tasks に title, tags カラム含む）
- [x] `tasks/repository.py` 実装（insert, get_by_id, get_all, update, get_max_task_number）※モジュールレベル関数
- [x] `tests/unit/tasks/test_repository.py`

## 2. MDファイル管理
- [x] `config.py` 作成（TASKS_DIR設定）
- [x] `tasks/md_store.py` 実装（create, read_frontmatter, read_full, exists, delete）※モジュールレベル関数
- [x] `tests/unit/tasks/test_md_store.py`

## 3. エラーハンドリング基盤
- [x] `exceptions.py` 作成（TaskManagerError, TaskNotFound, MdFileNotFound）
- [x] `exception_handlers.py` 作成 + main.py に登録

## 4. Service層
- [x] `tasks/schemas.py` 実装（TaskCreate, TaskUpdate, TaskSummary, TaskDetail, enums）
- [x] `tasks/service.py` 実装（create_task, get_task, list_tasks, update_task）
- [x] `dependencies.py` 作成（get_task_service）
- [x] `tests/unit/tasks/test_service.py`

## 5. Router層
- [x] `tasks/router.py` 実装（POST/GET/GET/{id}/PATCH/{id}）
- [x] `main.py` にrouter登録
- [x] `tests/integration/test_task_api.py`

## 6. CLI
- [x] `cli/api_client.py` 実装（httpxクライアント）
- [x] `cli/main.py` typerエントリポイント
- [x] `cli/commands/new.py`
- [x] `cli/commands/list.py`
- [x] `cli/commands/status.py`
- [x] pyproject.toml に CLI エントリポイント追加

---

## Notes

- CLI（`task new` / `task list` / `task status`）の自動テストは作成しない。Backend API のテストで主要ロジックはカバーされるため、CLI は手動スモークテストで確認する（architecture.md §11.5 の方針に準拠）。
- 2026-03-15: レビュー指摘で repository.update() にカラムホワイトリスト検証を追加、テストの monkeypatch 化、TASKS_DIR 参照方法の改善を実施。
- 2026-03-15: タスクID採番の競合状態（race condition）は個人ツールとして許容。PRIMARY KEY制約でデータ破損は防がれる。
