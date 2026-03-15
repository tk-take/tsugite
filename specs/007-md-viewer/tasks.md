# Tasks: Markdown File Viewer

## Status: Not Started

## 完了条件

- [ ] 全タスクが完了
- [ ] requirements.md の Acceptance Criteria 全チェック
- [ ] Biome lint/format がクリーン
- [ ] TypeScript 型エラーがない
- [ ] ruff lint/format がクリーン
- [ ] pytest テストが通る

---

## Phase 1: バックエンド — ファイル取得API

- [ ] Task 1: files モジュール実装 + タスクAPI拡張
  - 詳細: `app/files/` ディレクトリ作成（router.py / service.py / schemas.py）、`GET /files?path=...` エンドポイント実装、`Path.is_relative_to()` によるパストラバーサル防止、`config.py` に `TSUGITE_TASKBASE_DIR` 環境変数追加、`dependencies.py` に `get_file_service` 追加、`main.py` にルーター登録、`vite.config.ts` にプロキシ追加、タスクAPIレスポンスに `md_relative_path` フィールド追加（schemas.py / service.py）
  - 完了条件: `GET /files?path=tasks/_template.md` でファイル内容が返る、taskbase外パスで403、存在しないファイルで404、タスクAPIレスポンスに `md_relative_path` が含まれる

- [ ] Task 2: files API テスト
  - 詳細: `tests/integration/test_files.py` — 正常取得、パストラバーサル拒否（`../etc/passwd` 等）、存在しないファイル404、パス未指定400
  - 完了条件: pytest 全テスト通過

## Phase 2: フロントエンド — react-markdown 導入 + TaskContent 書き換え

- [ ] Task 3: react-markdown + remark-gfm 導入、TaskContent.tsx 書き換え
  - 詳細: `npm install react-markdown remark-gfm`、TaskContent.tsx を react-markdown ベースに書き換え、既存カラートークンに合わせたカスタムコンポーネント定義（見出し・リスト・チェックリスト・コードブロック・テーブル・引用・水平線・リンク・強調）、`onLinkClick` / `baseMdPath` props 追加、`lib/resolve-path.ts` 作成（リンクパス解決ユーティリティ）、`lib/types.ts` に `FileResponse` 型追加
  - 完了条件: タスク内容タブでMarkdownがリッチにレンダリングされる（見出し・リスト・チェックリスト・テーブル・コードブロック・引用・水平線が表示される）

## Phase 3: フロントエンド — MDファイルビューワー

- [ ] Task 4: MdViewer コンポーネント + TaskView/TaskInfoPanel 統合
  - 詳細: `MdViewer.tsx` 新規作成（ヘッダー + 閉じるボタン + ファイル内容レンダリング + 403/404エラーメッセージ区別）、`hooks/useFile.ts` 新規作成（`GET /files` フェッチ）、`TaskView.tsx` 変更（`viewingFile` state 追加、TaskInfoPanel/MdViewer 切り替え）、`TaskInfoPanel.tsx` 変更（`onMdLinkClick` props 追加、`task.md_relative_path` を `baseMdPath` として TaskContent に渡す）、`lib/types.ts` に `md_relative_path` フィールド追加
  - 完了条件: タスクファイル内のMDリンクをクリックするとビューワーが左パネルに表示される、閉じるボタンで元に戻れる、ビューワー内のリンクからさらにファイルを開ける、403/404でエラーメッセージが区別される

## Phase 4: テンプレート更新 + 仕上げ

- [ ] Task 5: taskbase/tasks/_template.md に「関連ドキュメント」セクション追加
  - 詳細: `## 備考` の後、`## 作業進捗` の前に `## 関連ドキュメント` セクションを追加
  - 完了条件: テンプレートに `## 関連ドキュメント` セクションが存在する

- [ ] Task 6: Biome lint/format + TypeScript型チェック + ruff lint/format
  - 詳細: `npx biome check --write src/`、`tsc --noEmit`、`uv run ruff check app/`、`uv run ruff format app/`、全体結合確認
  - 完了条件: lint/format/型チェック全クリーン、MDファイルビューワーが期待通り動作する

---

## 依存関係

```
Task 1 (バックエンドAPI)
  └→ Task 2 (APIテスト)
       └→ Task 4 (ビューワー統合) ─→ Task 6 (仕上げ)

Task 3 (TaskContent書き換え)
  └→ Task 4 (ビューワー統合)

Task 5 (テンプレート更新) ──────→ Task 6 (仕上げ)
```

- Task 1, 3, 5 は独立して並行実行可能
- Task 2 は Task 1 完了後
- Task 4 は Task 2, 3 完了後（APIとreact-markdownの両方が必要）
- Task 6 は Task 4, 5 完了後

---

## Notes

（実装中に発生した判断・メモを随時追記）
