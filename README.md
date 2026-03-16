# tsugite

Claude Codeセッションを複数タスクに対して自律的に並列実行し、Kanban UIで管理する個人用ローカルツール。

## 技術スタック

- **Backend**: Python 3.12+ / FastAPI / aiosqlite / python-frontmatter
- **CLI**: Typer（`task` コマンド）
- **Frontend**: Vite + React 19 / Tailwind CSS / xterm.js / SWR
- **DB**: SQLite (`~/.task-manager/db.sqlite`)
- **ターミナル管理**: tmux
- **パッケージ管理**: Python は uv、Node は npm

## 前提条件

- Python 3.12+
- Node.js (npm)
- [uv](https://docs.astral.sh/uv/) (Python パッケージマネージャー)
- tmux
- Claude Code CLI（セッション自律実行に必要）

## セットアップ

### リポジトリの取得

```bash
git clone <repo-url>
cd tsugite
git submodule update --init
```

### Backend

```bash
cd backend
uv sync          # 依存インストール
uv run uvicorn app.main:app    # サーバー起動（port 8000）
```

### Frontend

```bash
cd frontend
npm install      # 依存インストール
npm run dev      # 開発サーバー起動
```

## CLI の使い方

CLI は Backend の REST API クライアントとして動作するため、Backend の起動が前提。

```bash
cd backend
uv run task new       # 新規タスク作成
uv run task list      # タスク一覧
uv run task dispatch  # タスクをClaude Codeにディスパッチ
uv run task attach <id>  # セッションにアタッチ
uv run task status    # 全タスク・セッションの状態一覧
```

## 環境変数

| 変数名 | デフォルト値 | 用途 |
|---|---|---|
| `TSUGITE_DB_PATH` | `<project>/taskbase/db.sqlite` | SQLite ファイルパス |
| `TSUGITE_TASKS_DIR` | `<project>/taskbase/tasks` | タスク MD ファイルの保存先 |
