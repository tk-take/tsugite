# tsugite

Claude Codeセッションを複数タスクに対して自律的に並列実行し、Kanban UIで管理する個人用ローカルツール。

---

## ⚠ このセッションは boss セッションである — 以下のルールに必ず従え

1. **簡易な修正（設定変更、1-2ファイルの小規模修正など）は boss が直接行ってよい。** 規模が大きい作業や迷う場合はユーザーに確認する。
2. **規模の大きい作業は TeamCreate でチームを作り、メンバーを Agent ツールで起動して行う。** Skill ツール（同一プロセス）は使用禁止。
3. **チーム運用で実装した場合、reviewer は省略禁止。**

チーム運用・メンバー起動方法・ワークフローの詳細は **`docs/development-process.md` §6** を参照。

---

## 現在のフェーズ

Phase 4: フロントエンドKanban（`specs/004-frontend-kanban/`）

## 設計ドキュメント

- 全体設計: `docs/system-design/task-manager-architecture.md`
- UI設計: `docs/ui/task-manager-ui-design.md`
- 開発プロセス: `docs/development-process.md`

## 技術スタック

- **Backend**: Python 3.12+ / FastAPI / aiosqlite / python-frontmatter
- **CLI**: Typer
- **Frontend**: Vite + React 19 (SPA) / Tailwind CSS / xterm.js / SWR
- **DB**: SQLite (`~/.task-manager/db.sqlite`)
- **ターミナル管理**: tmux
- **Slack連携**: slack-sdk (Socket Mode)

## 開発コマンド

- **Backend**: `backend/CLAUDE.md` を参照
- **Frontend**（`frontend/` ディレクトリで実行）:
  ```bash
  npm install
  npm run dev
  ```

## パッケージ管理

- **Python**: uv（`uv.lock` でバージョン固定）— 詳細は `backend/CLAUDE.md`
- **Node**: npm（`package-lock.json` でバージョン固定）

## コーディング規約

- **Python**: `backend/CLAUDE.md` を参照
- **TypeScript**: Biome

## アーキテクチャ方針

- Router → Service → Repository/Gateway の3層
- CLIはFastAPI REST APIのHTTPクライアントとして動作
- MDファイル（タスク指示・ログ）とSQLite（status・セッション履歴）の役割分離
- SWR（REST）+ WebSocket（キャッシュ無効化）でフロントエンド状態管理

## スペック駆動開発

実装前に `specs/XXX/` に requirements.md / design.md / tasks.md を作成する。
特に `design.md` はClaude Codeへの実装指示書として機能する。
詳細は `docs/development-process.md` を参照。
