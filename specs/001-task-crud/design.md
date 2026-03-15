# Design: タスクCRUD

## Architecture Decision

architecture.md §5 に従い、Router → Service → Repository/md_store の3層構成で実装する。

- `tasks/router.py` — HTTPの入出力のみ
- `tasks/service.py` — ビジネスロジック（MD + DB の調整）
- `tasks/repository.py` — SQLite操作
- `tasks/md_store.py` — MDファイルの読み書き
- `tasks/schemas.py` — Pydanticモデル

Service層がRepositoryとmd_storeを組み合わせてタスクの作成・取得を行う。

## API Endpoints

### POST /tasks

タスクを新規作成する。

**Request**
```json
{
  "title": "ユーザー認証APIの実装",
  "body": "## 目的\nJWT認証を使ったログインAPIを実装する。\n\n## 要件\n- POST /auth/login エンドポイント\n- bcryptでパスワードハッシュ化",
  "priority": "high",
  "tags": ["backend", "auth"]
}
```

- `title`: 必須
- `body`: 任意（デフォルト空文字）
- `priority`: 任意（デフォルト "medium"、enum: low/medium/high）
- `tags`: 任意（デフォルト空配列）

**Response 201**
```json
{
  "id": "task-001",
  "title": "ユーザー認証APIの実装",
  "status": "todo",
  "priority": "high",
  "tags": ["backend", "auth"],
  "created_at": "2026-03-15T10:00:00",
  "updated_at": "2026-03-15T10:00:00",
  "md_path": "~/tasks/task-001.md"
}
```

### GET /tasks

タスク一覧を取得する。

**Query Parameters**
- `status`: 任意（backlog/todo/active/waiting/done/archive でフィルタ）

**Response 200**
```json
[
  {
    "id": "task-001",
    "title": "ユーザー認証APIの実装",
    "status": "todo",
    "priority": "high",
    "tags": ["backend", "auth"],
    "created_at": "2026-03-15T10:00:00",
    "updated_at": "2026-03-15T10:00:00",
    "md_path": "~/tasks/task-001.md",
    "md_missing": false
  }
]
```

### GET /tasks/{id}

タスク詳細を取得する。MD bodyを含む。

**Response 200**
```json
{
  "id": "task-001",
  "title": "ユーザー認証APIの実装",
  "status": "todo",
  "priority": "high",
  "tags": ["backend", "auth"],
  "body": "## 目的\nJWT認証を...",
  "created_at": "2026-03-15T10:00:00",
  "updated_at": "2026-03-15T10:00:00",
  "md_path": "~/tasks/task-001.md",
  "md_missing": false
}
```

**Error Cases**
| Status | Code | 条件 |
|--------|------|------|
| 404 | TASK_NOT_FOUND | 指定IDがDBに存在しない |

### PATCH /tasks/{id}

タスクのstatus/priorityを更新する。

**Request**
```json
{
  "status": "done",
  "priority": "low"
}
```

- すべてのフィールドが任意（部分更新）
- `status`: enum (backlog/todo/active/waiting/done/archive)
- `priority`: enum (low/medium/high)

**Response 200**
```json
{
  "id": "task-001",
  "title": "ユーザー認証APIの実装",
  "status": "done",
  "priority": "low",
  "tags": ["backend", "auth"],
  "created_at": "2026-03-15T10:00:00",
  "updated_at": "2026-03-15T10:00:01",
  "md_path": "~/tasks/task-001.md",
  "md_missing": false
}
```

**Error Cases**
| Status | Code | 条件 |
|--------|------|------|
| 404 | TASK_NOT_FOUND | 指定IDがDBに存在しない |
| 422 | VALIDATION_ERROR | 不正なstatus/priority値 |

## Data Model

### SQLiteスキーマ（001_init.sql）

```sql
CREATE TABLE IF NOT EXISTS tasks (
    id         TEXT PRIMARY KEY,   -- "task-001"
    title      TEXT NOT NULL,      -- タスクタイトル（MD消失時のフォールバック兼、一覧取得の高速化）
    md_path    TEXT NOT NULL,      -- "~/tasks/task-001.md"
    status     TEXT NOT NULL DEFAULT 'todo'
               CHECK(status IN ('backlog', 'todo', 'active', 'waiting', 'done', 'archive')),
    priority   TEXT NOT NULL DEFAULT 'medium'
               CHECK(priority IN ('low', 'medium', 'high')),
    tags       TEXT NOT NULL DEFAULT '[]',  -- JSON配列文字列 e.g. '["backend", "auth"]'
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    id         TEXT PRIMARY KEY,   -- UUID
    task_id    TEXT NOT NULL REFERENCES tasks(id),
    tmux_name  TEXT,               -- "task-001-3"
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at   TEXT,
    status     TEXT NOT NULL DEFAULT 'running'
               CHECK(status IN ('running', 'suspended', 'finished'))
);

CREATE TABLE IF NOT EXISTS slack_events (
    id          TEXT PRIMARY KEY,
    task_id     TEXT REFERENCES tasks(id),
    channel     TEXT NOT NULL,
    message     TEXT NOT NULL,
    received_at TEXT NOT NULL DEFAULT (datetime('now'))
);
```

Phase 1 では `tasks` テーブルのみ使用する。`sessions` と `slack_events` はスキーマだけ作成しておく。

### MDファイル構造

```markdown
---
id: task-001
title: ユーザー認証APIの実装
priority: high
tags: [backend, auth]
created: "2026-03-15"
---

## 目的
JWT認証を使ったログインAPIを実装する。

## 要件
- POST /auth/login エンドポイント
- bcryptでパスワードハッシュ化
```

### Pydanticモデル（schemas.py）

```python
from pydantic import BaseModel
from enum import Enum

class TaskStatus(str, Enum):
    backlog = "backlog"
    todo = "todo"
    active = "active"
    waiting = "waiting"
    done = "done"
    archive = "archive"

class TaskPriority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"

class TaskCreate(BaseModel):
    title: str
    body: str = ""
    priority: TaskPriority = TaskPriority.medium
    tags: list[str] = []

class TaskUpdate(BaseModel):
    status: TaskStatus | None = None
    priority: TaskPriority | None = None

class TaskSummary(BaseModel):
    """一覧用（bodyなし）"""
    id: str
    title: str
    status: TaskStatus
    priority: TaskPriority
    tags: list[str]
    created_at: str
    updated_at: str
    md_path: str
    md_missing: bool = False

class TaskDetail(TaskSummary):
    """詳細用（body含む）"""
    body: str = ""
```

## ディレクトリ構成（Phase 1 で追加するファイル）

```
backend/
├── app/
│   ├── exceptions.py              # TaskManagerError, TaskNotFound 等
│   ├── exception_handlers.py      # FastAPI例外ハンドラ登録
│   ├── config.py                  # 設定管理（TASKS_DIR等）
│   ├── tasks/
│   │   ├── __init__.py
│   │   ├── router.py
│   │   ├── service.py
│   │   ├── repository.py
│   │   ├── md_store.py
│   │   └── schemas.py
│   └── db/
│       └── migrations/
│           └── 001_init.sql
├── cli/
│   ├── __init__.py
│   ├── main.py                    # typerエントリポイント
│   ├── api_client.py              # REST APIクライアント
│   └── commands/
│       ├── __init__.py
│       ├── new.py
│       ├── list.py
│       └── status.py
└── tests/
    ├── unit/
    │   ├── __init__.py
    │   └── tasks/
    │       ├── __init__.py
    │       ├── test_service.py
    │       ├── test_repository.py
    │       └── test_md_store.py
    └── integration/
        ├── __init__.py
        └── test_task_api.py
```

## 各層の実装詳細

### config.py

```python
from pathlib import Path
import os

TASKS_DIR = Path(os.environ.get("TSUGITE_TASKS_DIR", "~/tasks")).expanduser()
```

環境変数 `TSUGITE_TASKS_DIR` でオーバーライド可能。テスト時にtmpディレクトリを指定する。

> **Note**: architecture.md §6.1 では `TASK_MANAGER_TASKS_DIR` だが、Phase 0 で DB パス等に `TSUGITE_` プレフィックスを採用済み（`TSUGITE_DB_PATH`）のため、統一して `TSUGITE_` を使用する。

### tasks/repository.py

SQLiteの `tasks` テーブルに対するCRUD操作。モジュールレベル関数として定義する（クラスにしない）。状態を持たず、`db` コネクションは呼び出し元から引数で受け取る。md_store も同様にモジュールレベル関数とする。Service のみクラスとして定義する。

```python
async def insert(db, id, title, md_path, status, priority, tags) -> dict
async def get_by_id(db, id) -> dict | None
async def get_all(db, status=None) -> list[dict]
async def update(db, id, **fields) -> dict | None
async def get_max_task_number(db) -> int
```

- `get_max_task_number`: `SELECT MAX(CAST(SUBSTR(id, 6) AS INTEGER)) FROM tasks` で現在の最大番号を取得。`SUBSTR(id, 6)` は `task-` プレフィックス（5文字）の次の文字からを意味する。IDフォーマット `task-XXX` が前提。
- `update`: 渡されたフィールドのみUPDATEする動的クエリ生成。`updated_at` は常に更新

### tasks/md_store.py

python-frontmatter を使ったMDファイルの読み書き。

```python
def create(tasks_dir, id, title, priority, tags, body) -> Path
def read_frontmatter(md_path) -> dict | None     # frontmatterのみ
def read_full(md_path) -> dict | None             # frontmatter + body
def exists(md_path) -> bool
def delete(md_path) -> bool                       # 補償用。削除成功でTrue、ファイル不在でFalse
```

- `create`: frontmatter付きMDファイルを書き出し、ファイルパスを返す
- `read_*`: ファイルが存在しなければ `None` を返す（例外は投げない）
- パスの `~` は展開して扱う

### tasks/service.py

Repository と md_store を組み合わせるビジネスロジック。

```python
class TaskService:
    async def create_task(self, db, create: TaskCreate) -> TaskDetail
    async def get_task(self, db, task_id: str) -> TaskDetail
    async def list_tasks(self, db, status: TaskStatus | None) -> list[TaskSummary]
    async def update_task(self, db, task_id: str, update: TaskUpdate) -> TaskSummary
```

- `create_task`:
  1. `repository.get_max_task_number()` で次のIDを決定
  2. `md_store.create()` でMDファイルを作成
  3. `repository.insert()` でDBに登録（title, tags含む）
  4. TaskDetail を返す
  - **障害時の補償**: 手順3のDB登録が失敗した場合、手順2で作成したMDファイルを削除する（best-effort）。削除にも失敗した場合はログ警告を出力し、孤立MDとして残す（個人ツールのため運用で対処可能）。
- `get_task`:
  1. `repository.get_by_id()` でDB取得（なければ TaskNotFound）
  2. `md_store.read_full()` でMD取得（なければ md_missing=True）
  3. DBとMDの情報をマージして TaskDetail を返す
- `list_tasks`:
  1. `repository.get_all()` でDB取得（title, tags はDBから取得）
  2. 各タスクの `md_store.exists()` を呼び、MD存在チェック
  3. MDがなければ md_missing=True
- `update_task`:
  1. `repository.update()` でDB更新（なければ TaskNotFound）
  2. 更新後のタスクを TaskSummary で返す

**注意**: title と tags を DB に持たせたことで、list_tasks での N+1 MD読み込みは不要になった。MD存在チェック（`exists()`）のみ N+1 だが、ファイル存在確認は軽量なため許容する。

### tasks/router.py

```python
router = APIRouter(prefix="/tasks", tags=["tasks"])

@router.post("/", status_code=201, response_model=TaskDetail)
@router.get("/", response_model=list[TaskSummary])
@router.get("/{task_id}", response_model=TaskDetail)
@router.patch("/{task_id}", response_model=TaskSummary)
```

Serviceのインスタンスは `dependencies.py` で `Depends` 注入。DBコネクションも同様。

**Router ハンドラの実装例:**

```python
from fastapi import APIRouter, Depends
from app.db.connection import get_db
from app.dependencies import get_task_service

router = APIRouter(prefix="/tasks", tags=["tasks"])

@router.post("/", status_code=201, response_model=TaskDetail)
async def create_task(
    body: TaskCreate,
    db=Depends(get_db),
    service: TaskService = Depends(get_task_service),
):
    return await service.create_task(db, body)
```

`get_db` は Phase 0 の `connection.py` で定義済みの非同期コンテキストマネージャを FastAPI Depends 用にラップして使う。

### dependencies.py

```python
from app.tasks.service import TaskService

def get_task_service() -> TaskService:
    return TaskService()
```

### exception_handlers.py

```python
from fastapi import Request
from fastapi.responses import JSONResponse
from app.exceptions import TaskManagerError

async def task_manager_error_handler(request: Request, exc: TaskManagerError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.error_code, "message": str(exc)},
    )
```

`main.py` で `app.add_exception_handler(TaskManagerError, task_manager_error_handler)` として登録。

### exceptions.py

```python
class TaskManagerError(Exception):
    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

class TaskNotFound(TaskManagerError):
    status_code = 404
    error_code = "TASK_NOT_FOUND"

    def __init__(self, task_id: str):
        super().__init__(f"Task not found: {task_id}")

class MdFileNotFound(TaskManagerError):
    status_code = 404
    error_code = "MD_FILE_NOT_FOUND"

    def __init__(self, md_path: str):
        super().__init__(f"MD file not found: {md_path}")
```

## Sequence Diagram

### タスク作成

```
CLI (task new <title> --body ... --priority ... --tags ...)
  │
  ├─ POST /tasks {title, body, priority, tags}
  │
  Router (db=Depends(get_db), service=Depends(get_task_service))
  │
  Service.create_task()
  ├─ repository.get_max_task_number(db)  → max_num
  ├─ task_id = f"task-{max_num + 1:03d}"
  ├─ md_store.create(tasks_dir, task_id, ...)  → md_path
  ├─ repository.insert(db, task_id, title, md_path, "todo", priority, tags)
  │   └─ [失敗時] md_store.delete(md_path)  ← 補償（best-effort）
  └─ return TaskDetail
```

### タスク一覧取得

```
CLI (task list)
  │
  ├─ GET /tasks?status=todo
  │
  Router
  │
  Service.list_tasks(status="todo")
  ├─ repository.get_all(db, status="todo")  → [db_rows]  (title, tags はDBから取得)
  ├─ for each row:
  │     md_store.exists(row.md_path)  → bool
  │     db_row + md_missing flag → TaskSummary
  └─ return [TaskSummary]
```

## Error Handling

architecture.md §8 に従い、以下のルールで実装する。

- **Repository層**: `aiosqlite` の例外をキャッチしてドメイン例外に変換（Phase 1 では基本的に発生しない想定）
- **md_store層**: ファイル不在は `None` を返す（例外にしない）。書き込み失敗は `IOError` をそのまま上げる
- **Service層**: Repository が `None` を返した場合に `TaskNotFound` を raise。md_store が `None` を返した場合は `md_missing=True` フラグを立てる
- **Router層**: ロジックなし。FastAPI例外ハンドラに委ねる

## CLI実装

### エントリポイント (cli/main.py)

```python
import typer
from cli.commands import new, list, status

app = typer.Typer()
app.command()(new.new)
app.command()(list.list_tasks)
app.command()(status.status)
```

### api_client.py

```python
import httpx

BASE_URL = "http://localhost:8000"

def post_task(title, body, priority, tags) -> dict
def get_tasks(status=None) -> list[dict]
def get_task(task_id) -> dict
def patch_task(task_id, **fields) -> dict
```

同期httpxクライアントを使用（CLIは同期で十分）。Backend未起動時は `httpx.ConnectError` をキャッチしてユーザーフレンドリーなエラーメッセージを表示。

### commands/new.py

```python
def new(
    title: str = typer.Argument(..., help="タスクのタイトル"),
    body: str = typer.Option("", help="タスクの説明"),
    priority: str = typer.Option("medium", help="優先度 (low/medium/high)"),
    tags: list[str] = typer.Option([], help="タグ"),
):
    result = api_client.post_task(title, body, priority, tags)
    typer.echo(f"Created: {result['id']} - {result['title']}")
```

### commands/list.py

```python
def list_tasks(
    status: str = typer.Option(None, help="ステータスでフィルタ"),
):
    tasks = api_client.get_tasks(status)
    # ステータスごとにグループ化して表示
```

## Security Considerations

- MDファイルのパスにはユーザー入力を含めない（task-XXX形式の自動採番のみ）
- SQLクエリはパラメータバインディングを使用（SQLインジェクション防止）
- CORSはPhase 0で設定済み（localhost:3000のみ）
