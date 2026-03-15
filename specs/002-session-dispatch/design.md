# Design: セッション管理・dispatch

## Architecture Decision

architecture.md §5 に従い、Router → Service → Repository/Gateway の3層構成で実装する。

- `sessions/router.py` — HTTPの入出力のみ
- `sessions/service.py` — ビジネスロジック（セッション作成 + tmux起動 + タスクstatus更新の調整）
- `sessions/repository.py` — SQLite操作（sessionsテーブル）
- `sessions/tmux_gateway.py` — tmuxコマンドのラッパー
- `sessions/schemas.py` — Pydanticモデル

SessionService（モジュールレベル関数群）は task_service（tasks.service）と tmux_gateway を組み合わせてディスパッチフローを実現する。ただしtasks.repositoryを直接呼ばず、tasks.serviceのモジュールレベル関数経由でタスクのstatus更新を行う。task_service は `from app.tasks import service as task_service` で直接 import する。

### Phase 2 のスコープ判断

`development-process.md` のフェーズ計画に従い、Hooks連携（POST /hooks/stop, /hooks/notification, /hooks/user-prompt-submit）は Phase 3 `specs/003-hooks-integration/` として分離する。Phase 2 はセッションのCRUD・tmux起動・CLIコマンドに集中する。

Phase 2 では、セッションの状態遷移は dispatch 時の `running` 設定のみ行う。hooks による自動遷移（finished, suspended への変更）は Phase 3 で実装する。

### イベントバスについて

architecture.md §2.4 ではDB書き込み時にイベントバスへpushする設計だが、イベントバスの消費者（WebSocket /ws/events）は Phase 4 で実装する。Phase 2 ではイベントバスの基盤を作らず、Phase 3 の hooks 実装時に一緒に導入する。Service層にイベント発行のコードを入れない。

## API Endpoints

### POST /tasks/{task_id}/dispatch

タスクに対して新規セッションを作成し、tmux + Claude Codeを起動する。

**Request**

リクエストボディなし。

**Response 201**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "task_id": "task-001",
  "tmux_name": "task-001-3",
  "started_at": "2026-03-15T10:00:00",
  "ended_at": null,
  "status": "running"
}
```

**Error Cases**
| Status | Code | 条件 |
|--------|------|------|
| 404 | TASK_NOT_FOUND | 指定タスクIDがDBに存在しない |
| 404 | MD_FILE_NOT_FOUND | タスクのMDファイルが存在しない |
| 409 | TASK_NOT_DISPATCHABLE | タスクのステータスが `todo` / `in_progress` 以外（例: `done`） |
| 409 | ACTIVE_SESSION_EXISTS | タスクに running/suspended なセッションが既に存在する |
| 502 | TMUX_COMMAND_FAILED | tmux未インストールまたはコマンド実行失敗 |

**内部処理シーケンス:**

```
Router
  │
  SessionService.dispatch(db, task_id)
  ├─ task = task_service.get_task(db, task_id)    → TaskDetail（存在確認 + MD読み取り）
  │   └─ [TaskNotFound → raise]
  ├─ if task.status not in ("todo", "in_progress"): raise TaskNotDispatchable
  ├─ if task.md_missing: raise MdFileNotFound(task.md_path)
  ├─ active_session = session_repository.get_active_by_task(db, task_id) → running/suspended セッション
  │   └─ [存在する場合] raise ActiveSessionExists(task_id, active_session.tmux_name)
  ├─ session_repository.count_by_task(db, task_id) → session_num
  ├─ tmux_name = f"{task_id}-{session_num + 1}"
  ├─ session_id = uuid4()
  ├─ session_repository.insert(db, session_id, task_id, tmux_name, "running")
  ├─ tmux_gateway.new_session(tmux_name, env={"TASK_ID": task_id, "SESSION_ID": session_id})
  │   └─ [失敗時] session_repository.update_status(db, session_id, "finished") ← 補償
  ├─ tmux_gateway.send_keys(tmux_name, claude_command)
  │   └─ claude_command = 'claude' (対話モード起動)
  ├─ md_content = task.body  ← TaskDetail.body（MDファイルの内容）を初回プロンプトとして使用
  ├─ tmux_gateway.send_text_via_buffer(tmux_name, md_content)
  │   └─ load-buffer + paste-buffer で送信
  ├─ if task.status == "todo": task_service.update_task(db, task_id, status="in_progress")
  └─ return SessionResponse
```

### GET /sessions

全セッション一覧を取得する。

**Query Parameters**
- `status`: 任意（running/suspended/finished でフィルタ）

**Response 200**
```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "task_id": "task-001",
    "tmux_name": "task-001-3",
    "started_at": "2026-03-15T10:00:00",
    "ended_at": null,
    "status": "running",
    "tmux_alive": true
  }
]
```

`tmux_alive` はtmuxセッションの実際の生存状態。DBの `status` が `running` でも tmux セッションが消失していれば `false`。`tmux_alive` チェック（`tmux_gateway.has_session()` 呼び出し）は `running` または `suspended` のセッションのみ行い、`finished` のセッションはチェックせず `tmux_alive=False` 固定とする。

### GET /tasks/{task_id}/sessions

タスクに紐づくセッション履歴を取得する。

**Response 200**

GET /sessions と同じスキーマの配列。`started_at` 降順。`tmux_alive` チェックは GET /sessions と同様、`running` または `suspended` のセッションのみ行い、`finished` はチェックしない。

**Error Cases**
| Status | Code | 条件 |
|--------|------|------|
| 404 | TASK_NOT_FOUND | 指定タスクIDがDBに存在しない |

### GET /sessions/{session_id}

セッション詳細を取得する。

**Response 200**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "task_id": "task-001",
  "tmux_name": "task-001-3",
  "started_at": "2026-03-15T10:00:00",
  "ended_at": null,
  "status": "running",
  "tmux_alive": true
}
```

**Error Cases**
| Status | Code | 条件 |
|--------|------|------|
| 404 | SESSION_NOT_FOUND | 指定セッションIDがDBに存在しない |

**副作用:** DBでは `running` だが tmux セッションが消失している場合、`sessions.status` を `finished` に、`ended_at` を現在時刻に自動修復する（`tasks.status` は変更しない）。レスポンスの `status` は修復後の値（`finished`）を返す。

## Data Model

### sessionsテーブル（001_init.sql で作成済み）

```sql
CREATE TABLE IF NOT EXISTS sessions (
    id         TEXT PRIMARY KEY,   -- UUID
    task_id    TEXT NOT NULL REFERENCES tasks(id),
    tmux_name  TEXT,               -- "task-001-3"
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at   TEXT,
    status     TEXT NOT NULL DEFAULT 'running'
               CHECK(status IN ('running', 'suspended', 'finished'))
);
```

Phase 1 の `001_init.sql` で sessions テーブルのスキーマは作成済み。sessions テーブルに対する追加マイグレーションは不要。

### tasksテーブルのマイグレーション（002_update_task_status.sql）

Phase 1 の `001_init.sql` では tasks テーブルの CHECK 制約が `('backlog', 'todo', 'active', 'waiting', 'done', 'archive')` となっており、Phase 2 で使用する `in_progress` が含まれていない。また `backend/app/tasks/schemas.py` の `TaskStatus` enum にも `active`/`waiting` が残っている。以下の変更が必要:

**1. マイグレーションファイル `backend/app/db/migrations/002_update_task_status.sql`:**

SQLite は ALTER TABLE で CHECK 制約を変更できないため、テーブル再作成で対応する。

```sql
-- 既存データの active/waiting を in_progress に変換しつつ、CHECK 制約を更新
CREATE TABLE tasks_new (
    id         TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    md_path    TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'todo'
               CHECK(status IN ('backlog', 'todo', 'in_progress', 'done', 'archive')),
    priority   TEXT NOT NULL DEFAULT 'medium'
               CHECK(priority IN ('low', 'medium', 'high')),
    tags       TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
INSERT INTO tasks_new (id, title, md_path, status, priority, tags, created_at, updated_at)
    SELECT id, title, md_path,
           CASE WHEN status IN ('active', 'waiting') THEN 'in_progress' ELSE status END,
           priority, tags, created_at, updated_at
    FROM tasks;
DROP TABLE tasks;
ALTER TABLE tasks_new RENAME TO tasks;
```

**2. `backend/app/tasks/schemas.py` の TaskStatus enum 変更:**

`active`/`waiting` を削除し `in_progress` を追加する。

```python
class TaskStatus(StrEnum):
    backlog = "backlog"
    todo = "todo"
    in_progress = "in_progress"
    done = "done"
    archive = "archive"
```

**3. マイグレーション実行の組み込み:**

既存の `backend/app/db/database.py` の初期化処理（`001_init.sql` を実行している箇所）に `002_update_task_status.sql` の実行を追加する。マイグレーション済みかどうかの判定は、tasks テーブルの CHECK 制約に `in_progress` が含まれるかで判断するか、シンプルに冪等な再作成（IF NOT EXISTS は使えないため、テーブル存在チェック後に実行）とする。

### Pydanticモデル（sessions/schemas.py）

```python
from pydantic import BaseModel
from enum import Enum


class SessionStatus(str, Enum):
    running = "running"
    suspended = "suspended"
    finished = "finished"


class SessionResponse(BaseModel):
    """セッション情報"""
    id: str
    task_id: str
    tmux_name: str
    started_at: str
    ended_at: str | None = None
    status: SessionStatus
    tmux_alive: bool = False
```

## ディレクトリ構成（Phase 2 で追加するファイル）

```
backend/
├── app/
│   ├── exceptions.py              # TaskNotDispatchable, SessionNotFound, TmuxCommandFailed, ActiveSessionExists を追加
│   ├── dependencies.py            # （変更なし。SessionServiceはモジュールレベル関数のためDI不要）
│   ├── main.py                    # sessions router を登録
│   ├── sessions/
│   │   ├── __init__.py
│   │   ├── router.py              # POST /tasks/{id}/dispatch, GET /sessions, GET /sessions/{id}, GET /tasks/{id}/sessions
│   │   ├── service.py             # dispatch, セッション取得, tmux生存確認
│   │   ├── repository.py          # sessionsテーブルCRUD
│   │   ├── tmux_gateway.py        # tmuxコマンドラッパー
│   │   └── schemas.py             # SessionResponse, SessionStatus
│   └── tasks/
│       └── service.py             # （変更なし。既存のupdate_taskを利用）
├── cli/
│   ├── api_client.py              # dispatch, get_sessions, attach 用メソッド追加
│   └── commands/
│       ├── dispatch.py            # task dispatch コマンド
│       └── attach.py              # task attach コマンド
└── tests/
    ├── unit/
    │   └── sessions/
    │       ├── __init__.py
    │       ├── test_service.py
    │       ├── test_repository.py
    │       └── test_tmux_gateway.py
    └── integration/
        └── test_session_api.py
```

## 各層の実装詳細

### sessions/repository.py

SQLiteの `sessions` テーブルに対するCRUD操作。モジュールレベル関数（Phase 1 の tasks/repository.py と同じスタイル）。

```python
async def insert(db, id: str, task_id: str, tmux_name: str, status: str) -> dict
async def get_by_id(db, id: str) -> dict | None
async def get_all(db, status: str | None = None) -> list[dict]
async def get_by_task_id(db, task_id: str) -> list[dict]
async def get_active_by_task(db, task_id: str) -> dict | None
async def count_by_task(db, task_id: str) -> int
async def update_status(db, id: str, status: str, ended_at: str | None = None) -> dict | None
```

- `get_active_by_task`: `SELECT * FROM sessions WHERE task_id = ? AND status IN ('running', 'suspended') ORDER BY started_at DESC LIMIT 1` で running/suspended セッションを取得
- `count_by_task`: `SELECT COUNT(*) FROM sessions WHERE task_id = ?` でセッション通番を決定
- `update_status`: status と ended_at を更新。Phase 3 の hooks から呼ばれることを想定
- `get_all`: status パラメータで任意フィルタ
- `get_by_task_id`: `started_at DESC` で返す

### sessions/tmux_gateway.py

tmuxコマンドのラッパー。`asyncio.create_subprocess_exec` で非同期実行。

```python
async def is_available() -> bool
async def new_session(name: str, env: dict[str, str] | None = None) -> None
async def send_keys(name: str, keys: str) -> None
async def send_text_via_buffer(name: str, text: str) -> None
async def has_session(name: str) -> bool
async def kill_session(name: str) -> None
async def list_sessions() -> list[str]
```

- `is_available`: `tmux -V` が成功するかチェック。tmux未インストール時は `False`
- `new_session`: `tmux new-session -d -s {name} -e TASK_ID={task_id} -e SESSION_ID={session_id}`。`-d` でデタッチ状態で起動
- `send_keys`: `tmux send-keys -t {name} '{keys}' Enter`。Claude Codeの起動コマンド送信に使用
- `send_text_via_buffer`: 一時ファイル → `tmux load-buffer` → `tmux paste-buffer -t {name}` → `send-keys Enter`。長大テキスト（MDファイル内容）の送信に使用
- `has_session`: `tmux has-session -t {name}` の終了コードで判定
- `list_sessions`: `tmux list-sessions -F '#{session_name}'` でセッション名一覧を取得
- すべてのtmuxコマンド失敗時は `TmuxCommandFailed` をraiseする

**シェルコマンドインジェクション対策:** tmuxセッション名はタスクIDと通番から生成されるため、ユーザー入力を直接含まない。MDファイル内容は `load-buffer` + `paste-buffer` 経由で送信するため、シェル解釈やエスケープの問題が発生しない。すべてのサブプロセス呼び出しは `asyncio.create_subprocess_exec`（`shell=False`）を使い、`subprocess.run(shell=True)` は使用しない。

### sessions/service.py

ディスパッチのビジネスロジック。モジュールレベル関数として実装する（Phase 1 の `tasks/service.py` と同じスタイル）。`task_service` のモジュールレベル関数を直接 import して使う。

```python
# モジュールレベル関数（クラスではない）
from app.tasks import service as task_service

async def dispatch(db, task_id: str) -> SessionResponse
async def get_session(db, session_id: str) -> SessionResponse
async def list_sessions(db, status: str | None = None) -> list[SessionResponse]
async def list_sessions_by_task(db, task_id: str) -> list[SessionResponse]
async def _check_tmux_alive(session: dict) -> SessionResponse
async def _repair_lost_session(db, session: dict) -> None
```

- `dispatch`:
  1. `task_service.get_task(db, task_id)` でタスク取得（存在確認 + MD内容取得）
  2. `task.status` が `todo` / `in_progress` 以外なら `TaskNotDispatchable` をraise
  3. `md_missing=True` なら `MdFileNotFound` をraise
  4. running/suspended なセッションが存在する場合 `ActiveSessionExists` をraise（tmux_name を含める）
  5. `tmux_gateway.is_available()` で tmux 確認（不可なら `TmuxCommandFailed`）
  6. `session_repository.count_by_task(db, task_id)` でセッション通番を決定
  7. `tmux_name = f"{task_id}-{session_num + 1}"`
  8. `session_id = str(uuid4())`
  9. `session_repository.insert(db, session_id, task_id, tmux_name, "running")`
  10. `tmux_gateway.new_session(tmux_name, env={"TASK_ID": task_id, "SESSION_ID": session_id})`
  11. tmux起動失敗時: `session_repository.update_status(db, session_id, "finished")` で補償
  12. `tmux_gateway.send_keys(tmux_name, "claude")` で Claude Code を対話モード起動
  13. Claude Code 起動後、`task_service.get_task()` が返す `TaskDetail.body`（MDファイルの内容）を初回プロンプトとして `tmux_gateway.send_text_via_buffer(tmux_name, task.body)` で送信
  14. `task.status == "todo"` の場合のみ `task_service.update_task(db, task_id, TaskUpdate(status=TaskStatus.in_progress))`
  15. `SessionResponse` を返す

- `_check_tmux_alive`:
  1. `session["status"]` が `running` または `suspended` の場合のみ `tmux_gateway.has_session()` を呼ぶ
  2. `finished` の場合は `tmux_alive=False` 固定（チェック不要）
  3. tmux が消失していれば `_repair_lost_session` を呼ぶ

- `_repair_lost_session`:
  1. `session_repository.update_status(db, session_id, "finished", ended_at=now)`
  2. tasks.status は変更しない（タスク status はユーザーが手動管理するため）
  3. ログ WARNING を出力（architecture.md §8.4「tmuxセッション消失 → DBを自動修復」に準拠）

### Claude Code起動の詳細

dispatch時のClaude Code起動は以下の手順:

1. `tmux new-session -d -s {tmux_name} -e TASK_ID={task_id} -e SESSION_ID={session_id}` でtmuxセッション起動
2. `tmux send-keys -t {tmux_name} 'claude' Enter` でclaude対話モード起動
3. Claude Code起動完了を待つ（`await asyncio.sleep(2)` で2秒待機。代替案は後述）
4. MDファイル内容を一時ファイル経由で `tmux load-buffer` + `tmux paste-buffer` で送信し、Enter を `send-keys` で送信

**MDファイル内容の送信方式（`send_keys` ではなく `load-buffer` + `paste-buffer` を使用）:**

`tmux send-keys` は長大テキストやエスケープが必要な文字（シングルクォート、バックスラッシュ等）の扱いが不安定なため、以下の方式を採用する:

1. MDファイル内容を一時ファイル（`tempfile.NamedTemporaryFile`）に書き出す
2. `tmux load-buffer {tmp_path}` でtmuxバッファに読み込む
3. `tmux paste-buffer -t {tmux_name}` でペーンに貼り付ける
4. `tmux send-keys -t {tmux_name} '' Enter` でEnterキーを送信して確定する
5. 一時ファイルを削除する

この方式により、テキスト長やエスケープの問題を回避できる。`tmux_gateway` に `send_text_via_buffer(name: str, text: str)` メソッドを追加する。

**Claude Code起動待ちの代替案（`tmux capture-pane` ポーリング）:**

step 3 の sleep ベースの待ち合わせの代替として、`tmux capture-pane -p -t {tmux_name}` でペーンの表示内容を取得し、Claude Codeのプロンプト文字列（例: `>`）が表示されるまでポーリングする方式がある。タイムアウト（10秒程度）を設定し、超過した場合は `TmuxCommandFailed` を raise する。Phase 2 では sleep ベースで実装し、安定性に問題がある場合にポーリング方式へ切り替える。

**未決事項:**
- `claude` コマンドに渡す追加フラグ（`--allowedTools` 等）の指定方法は Phase 3 のhooks設定と合わせて検討する

### sessions/router.py

```python
router = APIRouter(tags=["sessions"])

@router.post("/tasks/{task_id}/dispatch", status_code=201, response_model=SessionResponse)
@router.get("/sessions", response_model=list[SessionResponse])
@router.get("/sessions/{session_id}", response_model=SessionResponse)
@router.get("/tasks/{task_id}/sessions", response_model=list[SessionResponse])
```

`/tasks/{task_id}/dispatch` と `/tasks/{task_id}/sessions` はタスクのサブリソースとして sessions の router に配置する。tasks の router には追加しない。

### dependencies.py への追加

`SessionService` はモジュールレベル関数のため、DI用のファクトリ関数は不要。Router から `app.sessions.service` を直接 import して使う（Phase 1 の `tasks/router.py` が `tasks/service.py` を直接 import しているのと同じパターン）。`dependencies.py` への追加は不要。

### exceptions.py への追加

```python
class TaskNotDispatchable(TaskManagerError):
    status_code = 409
    error_code = "TASK_NOT_DISPATCHABLE"

    def __init__(self, task_id: str, current_status: str):
        super().__init__(f"Task {task_id} is not dispatchable (status: {current_status}). Only 'todo' and 'in_progress' tasks can be dispatched.")


class SessionNotFound(TaskManagerError):
    status_code = 404
    error_code = "SESSION_NOT_FOUND"

    def __init__(self, session_id: str):
        super().__init__(f"Session not found: {session_id}")


class TmuxCommandFailed(TaskManagerError):
    status_code = 502
    error_code = "TMUX_COMMAND_FAILED"

    def __init__(self, message: str = "tmux command failed"):
        super().__init__(message)


class ActiveSessionExists(TaskManagerError):
    status_code = 409
    error_code = "ACTIVE_SESSION_EXISTS"

    def __init__(self, task_id: str, tmux_name: str):
        self.tmux_name = tmux_name
        super().__init__(f"Task {task_id} has an active session: {tmux_name}. Use 'task attach {tmux_name}' to connect.")
```

`SessionNotFound` は architecture.md §8.2 に定義済み。`TmuxCommandFailed` は tmux 未インストール・コマンド実行失敗を表す。status_code は 502（外部サービス障害に準じる）。`ActiveSessionExists` は in_progress タスクに running/suspended セッションが既に存在する場合に返す。レスポンスに tmux_name を含め、CLI側で attach を案内する。

## CLI実装

### commands/dispatch.py

```python
def dispatch(
    task_id: str = typer.Argument(None, help="タスクID（省略時はfzfで選択）"),
):
    if task_id is None:
        # GET /tasks?status=todo と GET /tasks?status=in_progress で一覧取得
        tasks = api_client.get_tasks(status="todo") + api_client.get_tasks(status="in_progress")
        if not tasks:
            typer.echo("No dispatchable tasks (status: todo or in_progress)")
            raise typer.Exit()
        # fzf でインタラクティブ選択
        task_id = _select_with_fzf(tasks)

    try:
        result = api_client.dispatch_task(task_id)
        typer.echo(f"Dispatched: {result['tmux_name']} (session: {result['id']})")
        typer.echo(f"Attach with: task attach {result['tmux_name']}")
    except ApiError as e:
        if e.error_code == "ACTIVE_SESSION_EXISTS":
            # 既存セッションがある場合は attach を案内
            typer.echo(f"Active session exists: {e.detail.get('tmux_name', 'unknown')}")
            typer.echo(f"Attach with: task attach {e.detail.get('tmux_name', '')}")
        else:
            raise
```

**fzf連携:** `subprocess.run(["fzf"], input=..., capture_output=True)` でfzfを起動。入力にはタスクID + title を改行区切りで渡す。fzf未インストール時はフォールバックとして番号選択式のプロンプトを表示する。

### commands/attach.py

```python
def attach(
    target: str = typer.Argument(..., help="セッションIDまたはtmuxセッション名"),
):
    # tmux attach-session -t {target} を直接実行
    os.execvp("tmux", ["tmux", "attach-session", "-t", target])
```

`os.execvp` でプロセスを置き換える（CLIプロセスをtmuxに引き渡す）。

### api_client.py への追加

```python
def dispatch_task(task_id: str) -> dict
def get_sessions(status: str | None = None) -> list[dict]
def get_task_sessions(task_id: str) -> list[dict]
def get_session(session_id: str) -> dict
```

## Sequence Diagram

### ディスパッチフロー（architecture.md §3.1 の具体化）

```
CLI (task dispatch)
  │
  ├─ GET /tasks?status=todo
  ├─ fzf でタスク選択 → task-001
  ├─ POST /tasks/task-001/dispatch
  │
  Router (db=Depends(get_db))
  │
  session_service.dispatch(db, "task-001")
  ├─ task = task_service.get_task(db, "task-001")    → TaskDetail (body含む)
  │   └─ [TaskNotFound → raise]
  ├─ if task.status not in ("todo", "in_progress"): raise TaskNotDispatchable
  ├─ if task.md_missing: raise MdFileNotFound(task.md_path)
  ├─ session_repository.get_active_by_task(db, "task-001") → None (active session なし)
  ├─ tmux_gateway.is_available()              → True
  ├─ session_repository.count_by_task(db, "task-001")  → 2
  ├─ tmux_name = "task-001-3"
  ├─ session_id = uuid4()
  ├─ session_repository.insert(db, session_id, "task-001", "task-001-3", "running")
  ├─ tmux_gateway.new_session("task-001-3", env={TASK_ID, SESSION_ID})
  ├─ tmux_gateway.send_keys("task-001-3", "claude")
  ├─ tmux_gateway.send_text_via_buffer("task-001-3", task.body)  ← TaskDetail.body を初回プロンプトとして送信
  ├─ if task.status == "todo": task_service.update_task(db, "task-001", status="in_progress")
  └─ return SessionResponse

  CLI表示:
    Dispatched: task-001-3 (session: 550e8400-...)
    Attach with: task attach task-001-3
```

### セッション再開フロー（architecture.md §3.2 の具体化）

```
CLI (task dispatch task-001)
  │
  ├─ POST /tasks/task-001/dispatch
  │
  session_service.dispatch(db, "task-001")
  ├─ task_service.get_task(db, "task-001")    → TaskDetail (蓄積された実施ログ含む)
  ├─ session_repository.count_by_task(db, "task-001")  → 3  (過去3回実行済み)
  ├─ tmux_name = "task-001-4"
  ├─ ... (通常のディスパッチフローと同一)
  ├─ tmux_gateway.send_text_via_buffer("task-001-4", md_content)  ← 実施ログ含むMD全文
  └─ Claude Codeが過去の実施ログからコンテキスト復元
```

### tmuxセッション消失修復フロー

```
GET /sessions/550e8400-...
  │
  session_service.get_session(db, "550e8400-...")
  ├─ session_repository.get_by_id(db, "550e8400-...")  → {status: "running", tmux_name: "task-001-3"}
  ├─ _check_tmux_alive(session)
  │   ├─ tmux_gateway.has_session("task-001-3")        → False (消失)
  │   └─ _repair_lost_session(db, session)
  │       ├─ session_repository.update_status(db, "550e8400-...", "finished", ended_at=now)
  │       └─ logging.warning("tmux session lost: task-001-3, auto-repaired")
  │       （tasks.status は変更しない）
  └─ return SessionResponse(status="finished", tmux_alive=False)
```

## Error Handling

architecture.md §8 に従い、以下のルールで実装する。

- **tmux_gateway層**: tmuxコマンドの失敗（非ゼロ終了コード）を `TmuxCommandFailed` に変換。`has_session` は例外を投げず `bool` を返す
- **session_repository層**: `get_by_id` が `None` を返した場合は Service 層で `SessionNotFound` に変換
- **Service層**: dispatch の途中失敗時の補償処理（tmux起動失敗 → DB status を finished に更新）
- **Router層**: ロジックなし。FastAPI例外ハンドラに委ねる

### 障害パターンと対処（architecture.md §8.4 の具体化）

| 障害パターン | 対処 |
|---|---|
| tmuxセッション消失 | `_repair_lost_session` でsessions.statusをfinishedに自動修復（tasks.statusは変更しない）。修復後のデータを正常レスポンスとして返す |
| tmux未インストール/未起動 | `tmux_gateway.is_available()` で事前チェック → `TmuxCommandFailed` |
| dispatch中のtmux起動失敗 | DB補償（session status → finished）後に `TmuxCommandFailed` を raise |
| dispatch中のClaude Code起動失敗 | tmuxセッション自体は残る。Claude Code の起動失敗は検知が難しいため、Phase 3 の hooks（Stop イベント未到達）で対応 |

## Security Considerations

- tmuxセッション名はシステム生成（`task-XXX-N` 形式）のため、インジェクションリスクなし
- MDファイル内容は `load-buffer` + `paste-buffer` で送信するため、シェル解釈やエスケープの問題が発生しない
- `asyncio.create_subprocess_exec`（shell=False）を使用し、シェルインジェクションを防止
- 環境変数の TASK_ID / SESSION_ID は tmux -e で注入し、シェル変数展開を経由しない

## テスト方針

### 単体テスト（最も厚く）

- `test_service.py`: dispatch フローの全ステップをモックで検証
  - 正常系: task取得 → session作成 → tmux起動 → claude起動 → status更新（todo→in_progress）
  - in_progressタスクのdispatch（statusそのまま）
  - running/suspendedセッション存在時のActiveSessionExistsエラー
  - MD不在時の拒否
  - tmux不可時の拒否
  - tmux起動失敗時のDB補償
  - tmuxセッション消失時の自動修復（sessions.statusのみ変更）
- `test_repository.py`: SQLite in-memory で sessions テーブルの CRUD
- `test_tmux_gateway.py`: `asyncio.create_subprocess_exec` をモックしてコマンド組み立てを検証

### 統合テスト（薄く）

- `test_session_api.py`: FastAPI TestClient + SQLite in-memory + tmux_gateway モックで API → Service → DB の結合を検証

### テストしないもの

- CLIコマンド（手動スモークテスト）
- tmux実際の起動・接続（手動スモークテスト）
- fzf連携（手動スモークテスト）
