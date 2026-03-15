# Design: Hooks連携

## Architecture Decision

architecture.md §5 に従い、hooks モジュールは薄い Router のみで構成する（architecture.md §5.4 で「serviceなし — task_service, session_serviceを直接呼ぶ」と規定）。EventBus は `app/event_bus.py` に配置し、アプリケーション全体で共有する。

### Phase 3 のスコープ判断

- hooks エンドポイント（3つ）+ macOS通知 + EventBus基盤 + WebSocket `/ws/events` が対象
- フロントエンドの SWR + WebSocket 統合は Phase 4 で実装
- EventBus は Phase 4 以降で本格利用するが、基盤と `/ws/events` は本 Phase で作る

### hooks router に service 層を設けない理由

hooks の処理は単純（session status 更新 + EventBus 発行 + 通知）であり、既存の `session_repository.update_status()` とEventBus発行で完結する。独自の service 層を作ると責務が session_service と重複する。ただし通知ロジック（macOS通知）は `hooks/notifier.py` に分離する。

## API Endpoints

### POST /hooks/stop

Claude Code の Stop イベントを受信し、セッションを stopped に遷移させ、macOS通知を送信する。ユーザーが成果物を確認するまで finished にはならない（tmux exit → tmux消失検知で finished に遷移）。

**Request**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Response 200**
```json
{
  "status": "ok"
}
```

**処理フロー:**
1. `session_repository.get_by_id(db, session_id)` でセッション取得
2. セッション未発見 → WARNING ログ + `{"status": "ok"}` を返す（冪等）
3. `sessions.status` が既に `stopped` → `{"status": "ok"}` を返す（冪等）
4. `session_repository.update_status(db, session_id, "stopped")`（`ended_at` は設定しない）
5. タスク情報取得 + `notifier.send_macos_notification(task_title, tmux_name, status="stopped")` — タイトル: "tsugite: ユーザー確認待ち"
6. `event_bus.publish(SessionStatusChanged(session_id=..., task_id=..., new_status="stopped"))`
7. `{"status": "ok"}` を返す

### POST /hooks/notification

Claude Code の Notification イベント（権限承認待ち・アイドル）を受信し、セッションを suspended に遷移させる。

**Request**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Response 200**
```json
{
  "status": "ok"
}
```

**処理フロー:**
1. `session_repository.get_by_id(db, session_id)` でセッション取得
2. セッション未発見 → WARNING ログ + `{"status": "ok"}` を返す（冪等）
3. `sessions.status` が既に `suspended` → `{"status": "ok"}` を返す（冪等）
4. `session_repository.update_status(db, session_id, "suspended")`
5. タスク情報取得: `task_repository.get_by_id(db, session["task_id"])` → タイトル取得
6. `notifier.send_macos_notification(title, tmux_name)` — 非同期、失敗しても継続
7. `event_bus.publish(SessionStatusChanged(session_id=..., task_id=..., new_status="suspended"))`
8. `{"status": "ok"}` を返す

### POST /hooks/user-prompt-submit

Claude Code の UserPromptSubmit イベントを受信し、セッションを running に遷移させる。

**Request**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Response 200**
```json
{
  "status": "ok"
}
```

**処理フロー:**
1. `session_repository.get_by_id(db, session_id)` でセッション取得
2. セッション未発見 → WARNING ログ + `{"status": "ok"}` を返す（冪等）
3. `sessions.status` が既に `running` → `{"status": "ok"}` を返す（冪等）
4. `session_repository.update_status(db, session_id, "running")`
5. `event_bus.publish(SessionStatusChanged(session_id=..., task_id=..., new_status="running"))`
6. `{"status": "ok"}` を返す

### WS /ws/events

EventBus のイベントをクライアントにリアルタイム配信する WebSocket エンドポイント。

**接続時:**
1. EventBus に購読者（asyncio.Queue）を登録
2. キューからイベントを取り出し、JSON 形式で WebSocket に送信するループを開始

**切断時:**
1. EventBus から購読者を解除
2. キューをクリーンアップ

**送信メッセージ形式:**
```json
{
  "type": "session_status_changed",
  "data": {
    "session_id": "550e8400-e29b-41d4-a716-446655440000",
    "task_id": "task-001",
    "new_status": "finished"
  }
}
```

## Data Model

### DB変更

Phase 2 で定義済みの `sessions.status` に `stopped` を追加（`running` / `suspended` / `stopped` / `finished`）。マイグレーション `003_add_session_stopped_status.sql` でCHECK制約を更新。`stopped` は CC停止後のユーザー確認待ち状態を表す。`ended_at` は `stopped` 時には設定せず、`finished` 遷移時にのみ設定する。

## EventBus 設計

### app/event_bus.py

asyncio ベースの in-process Pub/Sub。外部依存（Redis等）は不要。

```python
import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """Base event class."""
    type: str

    def to_dict(self) -> dict[str, Any]:
        raise NotImplementedError


@dataclass
class SessionStatusChanged(Event):
    """Fired when a session's status changes via hooks."""
    type: str = field(default="session_status_changed", init=False)
    session_id: str = ""
    task_id: str = ""
    new_status: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "data": {
                "session_id": self.session_id,
                "task_id": self.task_id,
                "new_status": self.new_status,
            },
        }


class EventBus:
    """In-process async event bus using asyncio.Queue."""

    def __init__(self) -> None:
        self._subscribers: list[asyncio.Queue[Event]] = []

    def subscribe(self) -> asyncio.Queue[Event]:
        """Add a subscriber and return its queue."""
        queue: asyncio.Queue[Event] = asyncio.Queue()
        self._subscribers.append(queue)
        logger.debug("EventBus: subscriber added (total: %d)", len(self._subscribers))
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Event]) -> None:
        """Remove a subscriber."""
        try:
            self._subscribers.remove(queue)
            logger.debug("EventBus: subscriber removed (total: %d)", len(self._subscribers))
        except ValueError:
            pass

    async def publish(self, event: Event) -> None:
        """Publish an event to all subscribers."""
        logger.info(
            "EventBus: publishing %s (subscribers: %d)",
            event.type,
            len(self._subscribers),
        )
        for queue in self._subscribers:
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning("EventBus: subscriber queue full, dropping event")


# Module-level singleton
event_bus = EventBus()
```

### EventBus のライフサイクル

- モジュールレベルシングルトン `event_bus` として生成（FastAPI lifespan でのセットアップ不要）
- `subscribe()` / `unsubscribe()` は WebSocket ハンドラから呼ぶ
- `publish()` は hooks router から呼ぶ

## Hooks Router 設計

### app/hooks/router.py

```python
router = APIRouter(prefix="/hooks", tags=["hooks"])

@router.post("/stop")
async def hook_stop(body: HookRequest, db = Depends(get_db)) -> HookResponse

@router.post("/notification")
async def hook_notification(body: HookRequest, db = Depends(get_db)) -> HookResponse

@router.post("/user-prompt-submit")
async def hook_user_prompt_submit(body: HookRequest, db = Depends(get_db)) -> HookResponse
```

各ハンドラは共通の `_process_hook()` ヘルパーを呼ぶ。違いは遷移先ステータスと通知の有無のみ。

```python
async def _process_hook(
    db: aiosqlite.Connection,
    session_id: str,
    new_status: str,
    notify: bool = False,
) -> HookResponse:
    session = await session_repository.get_by_id(db, session_id)
    if session is None:
        logger.warning("Hook received for unknown session: %s", session_id)
        return HookResponse(status="ok")

    if session["status"] == new_status:
        return HookResponse(status="ok")

    ended_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S") if new_status == "finished" else None
    await session_repository.update_status(db, session_id, new_status, ended_at=ended_at)

    if notify:
        task = await task_repository.get_by_id(db, session["task_id"])
        task_title = task["title"] if task else session["task_id"]
        await notifier.send_macos_notification(task_title, session["tmux_name"])

    await event_bus.publish(SessionStatusChanged(
        session_id=session_id,
        task_id=session["task_id"],
        new_status=new_status,
    ))

    return HookResponse(status="ok")
```

### app/hooks/schemas.py

```python
from pydantic import BaseModel


class HookRequest(BaseModel):
    """Webhook request from Claude Code hooks."""
    session_id: str


class HookResponse(BaseModel):
    """Webhook response."""
    status: str = "ok"
```

### app/hooks/notifier.py

macOS通知の送信を担当。`terminal-notifier` コマンドを実行する。

```python
import asyncio
import logging

logger = logging.getLogger(__name__)


async def send_macos_notification(task_title: str, tmux_name: str) -> None:
    """Send a macOS notification via terminal-notifier.

    Failures are logged but never raised — notification must not block hook processing.
    """
    try:
        proc = await asyncio.create_subprocess_exec(
            "terminal-notifier",
            "-title", "tsugite: ユーザー入力待ち",
            "-message", f"{task_title} — {tmux_name}",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            logger.warning("macOS notification failed: %s", stderr.decode())
    except Exception:
        logger.warning("macOS notification failed", exc_info=True)
```

**セキュリティ:** `terminal-notifier` は引数渡しのためインジェクションリスクはない。

## WebSocket イベント配信

### app/events/ws_handler.py

```python
import asyncio
import json
import logging

from fastapi import WebSocket, WebSocketDisconnect

from app.event_bus import event_bus

logger = logging.getLogger(__name__)


async def events_ws_handler(websocket: WebSocket) -> None:
    """Handle WebSocket connection for event streaming."""
    await websocket.accept()
    queue = event_bus.subscribe()

    try:
        while True:
            event = await queue.get()
            try:
                await websocket.send_text(json.dumps(event.to_dict()))
            except Exception:
                break
    except WebSocketDisconnect:
        pass
    finally:
        event_bus.unsubscribe(queue)
        logger.debug("WebSocket events client disconnected")
```

WebSocket エンドポイントの登録は `main.py` で行う:

```python
from app.events.ws_handler import events_ws_handler

@app.websocket("/ws/events")
async def ws_events(websocket: WebSocket):
    await events_ws_handler(websocket)
```

## Claude Code Hooks 設定

### hooks コマンドの設計

サーバー起動時に `.claude/settings.json` へ hooks 設定を配置し、Claude Code が hooks を発火できるようにする。Phase 2 で tmux セッションに注入された環境変数 `SESSION_ID` を利用する。

**hooks 設定の内容:**

```json
{
  "hooks": {
    "Stop": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "curl -s -X POST http://localhost:8000/hooks/stop -H 'Content-Type: application/json' -d '{\"session_id\": \"'$SESSION_ID'\"}' || true"
          }
        ]
      }
    ],
    "Notification": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "curl -s -X POST http://localhost:8000/hooks/notification -H 'Content-Type: application/json' -d '{\"session_id\": \"'$SESSION_ID'\"}' || true"
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "curl -s -X POST http://localhost:8000/hooks/user-prompt-submit -H 'Content-Type: application/json' -d '{\"session_id\": \"'$SESSION_ID'\"}' || true"
          }
        ]
      }
    ]
  }
}
```

**注意事項:**
- `|| true` により、バックエンド未起動時でも curl の失敗が Claude Code をブロックしない
- `$SESSION_ID` は tmux 環境変数から取得される（Phase 2 で `tmux new-session -e SESSION_ID=...` で注入済み）
- ポート番号 `8000` はデフォルト値。`app/config.py` の設定から取得すべきだが、hooks コマンドはシェルスクリプトのため、固定値を使う（設定可能にする場合は `TASK_MANAGER_PORT` 環境変数を参照）

### 設定ファイルの配置方式

サーバー起動時の lifespan で1回だけ `.claude/settings.json` を生成・更新する。dispatch のたびに毎回書く必要はない（hooks 設定はプロジェクト全体で共通であり、`$SESSION_ID` は環境変数として実行時に解決されるため）。

**実装場所:** `sessions/hooks_config.py` にロジックを配置し、`main.py` の lifespan から呼び出す。`sessions/service.py` の `dispatch()` からは呼ばない。

**設定ファイル管理:**

既存の `.claude/settings.json` を読み込み、`hooks` セクションのみをマージして書き戻す。他の設定（`allowedTools`、`permissions` 等）は保持する。`.claude/local.settings.json` には触れない（ユーザー個人の設定を壊さないため）。

```python
# sessions/hooks_config.py
import json
from pathlib import Path

HOOKS_CONFIG = { ... }  # 上記の hooks 設定

def ensure_hooks_config(project_dir: Path, port: int = 8000) -> None:
    """Ensure .claude/settings.json has hooks configuration.

    Reads existing settings.json, merges only the 'hooks' section, and writes back.
    Other settings are preserved. Does not touch .claude/local.settings.json.
    """
    settings_path = project_dir / ".claude" / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)

    existing = {}
    if settings_path.exists():
        existing = json.loads(settings_path.read_text())

    existing["hooks"] = _build_hooks_config(port)
    settings_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False))
```

**配置タイミング:** サーバー起動時の lifespan で1回だけ実行する。プロジェクトディレクトリは `config.py` から取得する。

## ディレクトリ構成（Phase 3 で追加するファイル）

```
backend/
├── app/
│   ├── event_bus.py              # EventBus（asyncioベース Pub/Sub）
│   ├── main.py                   # hooks router 登録 + WS /ws/events 登録
│   │
│   ├── hooks/
│   │   ├── __init__.py
│   │   ├── router.py             # POST /hooks/stop, /notification, /user-prompt-submit
│   │   ├── schemas.py            # HookRequest, HookResponse
│   │   └── notifier.py           # macOS通知（terminal-notifier）
│   │
│   ├── events/
│   │   ├── __init__.py
│   │   └── ws_handler.py         # WS /ws/events ハンドラ
│   │
│   └── sessions/
│       └── hooks_config.py       # Claude Code hooks 設定生成・配置
│
└── tests/
    ├── unit/
    │   ├── hooks/
    │   │   ├── __init__.py
    │   │   ├── test_router.py        # hooks エンドポイントのロジックテスト
    │   │   └── test_notifier.py      # macOS通知のテスト（subprocess モック）
    │   └── test_event_bus.py         # EventBus の Pub/Sub テスト
    └── integration/
        └── test_hook_api.py          # hooks API → DB 統合テスト
```

## Sequence Diagram

### Stop hookフロー

```
Claude Code (Stop event)
  │
  ├─ .claude/settings.json の hooks 設定に基づき command を実行
  │
  curl -s -X POST http://localhost:8000/hooks/stop \
    -d '{"session_id": "$SESSION_ID"}' || true
  │
  Router (POST /hooks/stop)
  │
  _process_hook(db, session_id, "stopped", notify=True)
  ├─ session_repository.get_by_id(db, session_id)
  │   └─ [None → WARNING log + return ok]
  ├─ if session["status"] == "stopped": return ok  (冪等)
  ├─ session_repository.update_status(db, session_id, "stopped")
  ├─ task_repository.get_by_id(db, session["task_id"]) → task title
  ├─ notifier.send_macos_notification(task_title, tmux_name, status="stopped")
  │   └─ terminal-notifier -title "tsugite: ユーザー確認待ち" -message "..."
  │       └─ [失敗時] WARNING log (処理は続行)
  ├─ event_bus.publish(SessionStatusChanged(...))
  │   └─ [WS /ws/events 購読者へ配信]
  └─ return {"status": "ok"}
```

### Notification hookフロー（suspended + macOS通知）

```
Claude Code (Notification event: permission_prompt / idle_prompt)
  │
  curl -s -X POST http://localhost:8000/hooks/notification \
    -d '{"session_id": "$SESSION_ID"}' || true
  │
  Router (POST /hooks/notification)
  │
  _process_hook(db, session_id, "suspended", notify=True)
  ├─ session_repository.get_by_id(db, session_id)
  ├─ if session["status"] == "suspended": return ok  (冪等)
  ├─ session_repository.update_status(db, session_id, "suspended")
  ├─ task_repository.get_by_id(db, session["task_id"]) → task title
  ├─ notifier.send_macos_notification(task_title, tmux_name)
  │   └─ terminal-notifier -title "tsugite: ユーザー入力待ち" -message "..."
  │       └─ [失敗時] WARNING log (処理は続行)
  ├─ event_bus.publish(SessionStatusChanged(...))
  └─ return {"status": "ok"}
```

### UserPromptSubmit hookフロー

```
User input → Claude Code (UserPromptSubmit event)
  │
  curl -s -X POST http://localhost:8000/hooks/user-prompt-submit \
    -d '{"session_id": "$SESSION_ID"}' || true
  │
  Router (POST /hooks/user-prompt-submit)
  │
  _process_hook(db, session_id, "running")
  ├─ session_repository.get_by_id(db, session_id)
  ├─ if session["status"] == "running": return ok  (冪等)
  ├─ session_repository.update_status(db, session_id, "running")
  ├─ event_bus.publish(SessionStatusChanged(...))
  └─ return {"status": "ok"}
```

### WebSocket イベント配信フロー

```
Browser → WS /ws/events
  │
  events_ws_handler(websocket)
  ├─ websocket.accept()
  ├─ queue = event_bus.subscribe()
  ├─ loop:
  │   ├─ event = await queue.get()
  │   └─ websocket.send_text(json.dumps(event.to_dict()))
  │
  [disconnect]
  └─ event_bus.unsubscribe(queue)
```

## Error Handling

- **hooks router**: セッション未発見は無視（200返却 + WARNINGログ）。バリデーションエラー（session_id 欠落）は FastAPI / Pydantic が 422 を返す
- **notifier**: macOS通知の失敗はWARNINGログのみ。hooks処理をブロックしない
- **EventBus**: キュー満杯時はイベントをドロップしてWARNINGログ。購読者の例外は他の購読者に影響しない
- **WebSocket**: クライアント切断時は購読解除してクリーンアップ。送信失敗時はループを抜けて切断処理

## Security Considerations

- hookエンドポイントはlocalhost上のClaude Codeからのみ呼ばれる想定。CORS設定（localhost限定）により外部からのアクセスは制限される
- `session_id` はUUIDのため推測困難。ただし認証は行わない（architecture.md §7 準拠）
- macOS通知は terminal-notifier を使用し引数渡しのためインジェクションリスクなし
- hookコマンドの `|| true` により、curl 失敗時のエラー出力が Claude Code の動作に影響しない

## テスト方針

### 単体テスト（最も厚く）

- `test_router.py`: hooks エンドポイントの全パターン
  - 正常系: 各hookでの status 遷移
  - セッション未発見時の無視（200返却）
  - 冪等性: 同じ状態への遷移は無視
  - EventBus へのイベント発行確認
  - notification hook での macOS 通知呼び出し確認
- `test_notifier.py`: `asyncio.create_subprocess_exec` をモックして terminal-notifier 呼び出しを検証
  - 正常系
  - terminal-notifier 失敗時のWARNINGログ
- `test_event_bus.py`: EventBus の Pub/Sub テスト
  - 購読者へのイベント配信
  - 購読者なしでのイベント発行（エラーにならない）
  - 購読解除

### 統合テスト（薄く）

- `test_hook_api.py`: FastAPI TestClient + SQLite in-memory で hooks API → DB の結合を検証
  - `POST /hooks/stop` → sessions.status が finished に更新される
  - `POST /hooks/notification` → sessions.status が suspended に更新される
  - `POST /hooks/user-prompt-submit` → sessions.status が running に更新される
  - 存在しないセッションへの hook → 200（エラーにならない）

### テストしないもの

- macOS通知の実際の表示（手動スモークテスト）
- WebSocket の実際の接続（手動スモークテスト）
- Claude Code hooks の実際の発火（手動スモークテスト）
- `.claude/settings.json` の実際の配置（手動スモークテスト）
