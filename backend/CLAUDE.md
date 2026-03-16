# Backend (tsugite)

Python 3.12+ / FastAPI バックエンド。

## 開発コマンド

```bash
# backend/ ディレクトリで実行
uv sync                                    # 依存インストール
uv run uvicorn app.main:app --reload       # 開発サーバー起動
uv run pytest tests/                       # テスト実行
uv run ruff check app/ tests/              # lint
uv run ruff format app/ tests/             # format
```

## アーキテクチャ

Router → Service → Repository/Gateway の3層構造。

| 層 | 責務 | 例 |
|---|---|---|
| Router | HTTP/WSエンドポイント定義、リクエスト/レスポンス変換 | `tasks/router.py` |
| Service | ビジネスロジック | `tasks/service.py` |
| Repository | SQLite CRUD | `tasks/repository.py` |
| Gateway | 外部システム連携（tmux等） | `sessions/tmux_gateway.py` |
| md_store | MDファイル読み書き | `tasks/md_store.py` |

### データ永続化

- **SQLite**: タスクのステータス・メタデータ、セッション履歴（`~/.task-manager/db.sqlite`）
- **MDファイル**: タスクの指示内容・ログ（`~/tasks/` 配下）

### イベントシステム

- `event_bus.py`: インプロセス非同期EventBus（asyncio.Queue）
- `events/ws_handler.py`: WebSocket `/ws/events` でフロントエンドにイベント配信

### ドメイン

| ドメイン | 役割 |
|---|---|
| tasks | タスクのCRUD、MDファイル管理 |
| sessions | Claude Codeセッション管理、tmux連携 |
| hooks | Claude Code hookからのコールバック受信 |
| events | WebSocketイベント配信 |
| slack | Slack連携（未実装） |
| terminal | ターミナル管理（未実装） |

## ディレクトリ構造

```
app/
├── main.py              # FastAPIアプリ定義、lifespan、ルーター登録
├── config.py            # TSUGITE_TASKS_DIR 設定
├── dependencies.py      # FastAPI Depends（get_db, get_task_service）
├── event_bus.py         # EventBus シングルトン
├── exceptions.py        # カスタム例外
├── exception_handlers.py
├── db/
│   ├── connection.py    # init_db, get_db コンテキストマネージャ
│   └── migrations/      # SQLマイグレーションファイル（番号順自動適用）
├── tasks/
│   ├── router.py
│   ├── service.py
│   ├── repository.py    # 関数ベース（クラスではない）
│   ├── schemas.py
│   └── md_store.py
├── sessions/
│   ├── router.py
│   ├── service.py
│   ├── repository.py
│   ├── schemas.py
│   ├── tmux_gateway.py
│   └── hooks_config.py
├── hooks/
│   ├── router.py
│   ├── schemas.py
│   └── notifier.py
├── events/
│   └── ws_handler.py
├── slack/               # 未実装
└── terminal/            # 未実装
tests/
├── conftest.py          # db_path, client フィクスチャ
├── unit/
└── integration/
```

## コーディング規約

- **formatter**: `ruff format`
- **linter**: `ruff check`（ルール: E, F, I, UP）
- **line-length**: 88
- **target-version**: py312
- 全ルートは `async def`
- DB接続は `aiosqlite`（非同期）
- Repository は**関数ベース**（クラスではない）、`dict` を返す
- テスト: `pytest` + `pytest-asyncio`（`asyncio_mode = "auto"`）

## DB

### テーブル

- **tasks**: id, title, md_path, status, priority, tags, created_at, updated_at
  - status: `backlog`, `todo`, `in_progress`, `done`, `archive`
  - priority: `low`, `medium`, `high`
- **sessions**: id, task_id, tmux_name, started_at, ended_at, status
  - status: `running`, `suspended`, `stopped`, `finished`
- **slack_events**: id, task_id, channel, message, received_at

### マイグレーション

- `app/db/migrations/` に `NNN_名前.sql` 形式で配置
- `schema_migrations` テーブルで適用済みを管理、ファイル名順に自動実行
- `init_db()` 起動時に未適用マイグレーションを実行

## 設定・環境変数

| 変数名 | デフォルト値 | 用途 |
|---|---|---|
| `TSUGITE_DB_PATH` | `<project>/taskbase/db.sqlite` | SQLiteファイルパス |
| `TSUGITE_TASKS_DIR` | `<project>/taskbase/tasks` | タスクMDファイルの保存先 |

## テスト

### 構成

- `tests/unit/` — 単体テスト
- `tests/integration/` — APIテスト（httpx AsyncClient経由）

### フィクスチャ（`conftest.py`）

- `db_path`: 一時ディレクトリにSQLiteを作成し `init_db` 実行
- `client`: `httpx.AsyncClient` + `ASGITransport` でFastAPIアプリに直接接続

```python
# 使用パターン
async def test_example(client: AsyncClient):
    resp = await client.get("/api/tasks")
    assert resp.status_code == 200
```

## 依存関係

パッケージ管理: **uv**（`uv.lock` でバージョン固定）

### 主要依存

- fastapi >= 0.115
- uvicorn[standard] >= 0.34
- aiosqlite >= 0.21
- python-frontmatter >= 1.1
- typer >= 0.15
- httpx >= 0.28

### dev依存

- ruff >= 0.11
- pytest >= 8
- pytest-asyncio >= 0.25
