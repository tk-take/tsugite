# Design: Claude Code セッション再開（Session Resume）

## Architecture Decision

既存の `specs/002-session-dispatch/` の設計を継続し、Router → Service → Repository/Gateway の3層構成で実装する。セッション再開は dispatch フローの変形であるため、`sessions/service.py` に `resume()` 関数を追加し、既存の dispatch ロジックと共通部分を内部関数で共有する。

### セッション ID 取得方針（2-step approach）

`claude -p` の非インタラクティブモードは `--output-format json` を指定すると `session_id` を含む JSON を返す。これを利用して dispatch を2段階で行う:

**Step 1: session_id を取得**
```python
result = subprocess.run(
    ["claude", "-p", initial_prompt, "--output-format", "json"],
    capture_output=True, text=True
)
claude_session_id = json.loads(result.stdout)["session_id"]
```

**Step 2: session_id を使って --resume でインタラクティスセッション起動**
```bash
claude --resume <claude_session_id> --model sonnet
```

**メリット**: ファイルスキャン不要・タイミング問題なし・並列セッション時でも確実に正しい ID を取得できる

**フォールバック:**
- `claude -p` の実行失敗・JSON パース失敗時は `claude_session_id = NULL` のまま通常の dispatch にフォールバック（dispatch は正常完了）
- ログに WARNING を出力

### 再開フローの設計

再開（resume）は「特定の Claude Code セッション ID を指定した dispatch」として設計する:

1. 元セッションの `claude_session_id` を取得
2. 通常の dispatch と同じ前提条件チェック（タスク状態、アクティブセッション有無）
3. 新しい tsugite セッションレコードを作成（新しい UUID、新しい tmux_name）
4. 新しい tmux セッションで `claude --resume <claude_session_id>` を起動
5. 新しいセッションの `claude_session_id` に元セッションと同じ値を設定（同じ会話コンテキスト）

## Data Model

### マイグレーション: `005_add_claude_session_id.sql`

```sql
ALTER TABLE sessions ADD COLUMN claude_session_id TEXT;
```

nullable カラムの追加のみ。既存レコードは `NULL` のままで問題なし。

### SessionResponse スキーマ変更

```python
class SessionResponse(BaseModel):
    """セッション情報"""
    id: str
    task_id: str
    tmux_name: str
    started_at: str
    ended_at: str | None = None
    status: SessionStatus
    status_changed_at: str | None = None
    tmux_alive: bool = False
    claude_session_id: str | None = None  # 追加
```

## API Endpoints

### POST /sessions/{session_id}/resume

指定セッションの Claude Code 会話コンテキストを引き継いで新しいセッションを作成・起動する。

**Request**

リクエストボディなし。

**Response 201**
```json
{
  "id": "new-session-uuid",
  "task_id": "task-001",
  "tmux_name": "task-001-4",
  "started_at": "2026-03-17T10:00:00",
  "ended_at": null,
  "status": "running",
  "status_changed_at": "2026-03-17T10:00:00",
  "tmux_alive": true,
  "claude_session_id": "original-claude-session-uuid"
}
```

**Error Cases**
| Status | Code | 条件 |
|--------|------|------|
| 404 | SESSION_NOT_FOUND | 指定セッション ID が DB に存在しない |
| 409 | SESSION_NOT_RESUMABLE | `claude_session_id` が NULL（セッション ID 未記録） |
| 409 | TASK_NOT_DISPATCHABLE | タスクのステータスが `todo` / `in_progress` 以外 |
| 409 | ACTIVE_SESSION_EXISTS | タスクに running/suspended/stopped セッションが既に存在 |
| 502 | TMUX_COMMAND_FAILED | tmux 未インストールまたはコマンド実行失敗 |

## Sequence Diagram

### dispatch 時のセッション ID 取得フロー（2-step）

```
session_service.dispatch(db, "task-001")
  ├─ ... (既存の dispatch フロー steps 1-11: タスク検証・tmux セッション作成) ...
  │
  ├─ # Step 1: -p モードで session_id を取得（新規追加）
  ├─ claude_session_id = await _fetch_claude_session_id(task_id)
  │   ├─ result = subprocess.run(
  │   │     ["claude", "-p", f"タスク {task_id} の作業を開始します",
  │   │      "--output-format", "json"],
  │   │     capture_output=True, text=True, timeout=30
  │   │   )
  │   ├─ if result.returncode == 0:
  │   │   └─ return json.loads(result.stdout)["session_id"]
  │   └─ else:
  │       ├─ logger.warning("Failed to fetch Claude session ID")
  │       └─ return None
  │
  ├─ if claude_session_id:
  │   └─ session_repository.update_claude_session_id(db, session_id, claude_session_id)
  │
  ├─ # Step 2: tmux に claude --resume または通常起動でプロンプト送信
  ├─ if claude_session_id:
  │   └─ tmux_gateway.send_text(tmux_name, f"claude --resume {claude_session_id}; ...")
  └─ else:
      └─ tmux_gateway.send_text_via_buffer(tmux_name, task.body)  ← 既存フロー

  └─ return SessionResponse (claude_session_id 含む)
```

### resume フロー

```
POST /sessions/{session_id}/resume
  │
  Router (db=Depends(get_db))
  │
  session_service.resume(db, session_id)
  ├─ source_session = session_repository.get_by_id(db, session_id)
  │   └─ [None → raise SessionNotFound]
  │
  ├─ if source_session.claude_session_id is None:
  │   └─ raise SessionNotResumable(session_id)
  │
  ├─ task = task_service.get_task(db, source_session.task_id)
  │   └─ [TaskNotFound → raise]
  │
  ├─ if task.status not in ("todo", "in_progress"): raise TaskNotDispatchable
  │
  ├─ active = session_repository.get_active_by_task(db, task_id)
  │   └─ [存在 → raise ActiveSessionExists]
  │
  ├─ tmux_gateway.is_available() → [False → raise TmuxCommandFailed]
  │
  ├─ session_num = session_repository.count_by_task(db, task_id)
  ├─ tmux_name = f"{task_id}-{session_num + 1}"
  ├─ new_session_id = uuid4()
  │
  ├─ session_repository.insert(db, new_session_id, task_id, tmux_name, "running",
  │                            claude_session_id=source_session.claude_session_id)
  │
  ├─ tmux_gateway.new_session_with_resume(tmux_name,
  │                                        claude_session_id=source_session.claude_session_id,
  │                                        env={TASK_ID, SESSION_ID},
  │                                        working_dir=TASKBASE_DIR)
  │   └─ claude --resume <claude_session_id> --model sonnet; tmux kill-session -t {name}
  │
  ├─ if task.status == "todo":
  │   └─ task_service.update_task(db, task_id, status="in_progress")
  │
  └─ return SessionResponse (新セッション)
```

## 各層の実装詳細

### sessions/repository.py への追加

```python
async def update_claude_session_id(
    db: aiosqlite.Connection, id: str, claude_session_id: str
) -> dict | None:
    """Update the claude_session_id for a session."""
    await db.execute(
        "UPDATE sessions SET claude_session_id = ? WHERE id = ?",
        (claude_session_id, id),
    )
    await db.commit()
    return await get_by_id(db, id)
```

`insert()` にも `claude_session_id` パラメータ（デフォルト `None`）を追加:

```python
async def insert(
    db: aiosqlite.Connection,
    id: str,
    task_id: str,
    tmux_name: str,
    status: str,
    claude_session_id: str | None = None,
) -> dict:
    await db.execute(
        """
        INSERT INTO sessions (id, task_id, tmux_name, status, status_changed_at, claude_session_id)
        VALUES (?, ?, ?, ?, datetime('now'), ?)
        """,
        (id, task_id, tmux_name, status, claude_session_id),
    )
    await db.commit()
    return await get_by_id(db, id)
```

### sessions/tmux_gateway.py への追加

```python
async def new_session_with_resume(
    name: str,
    claude_session_id: str,
    env: dict[str, str] | None = None,
    working_dir: Path | None = None,
) -> None:
    """Create a new detached tmux session that resumes a Claude Code session."""
    args = ["new-session", "-d", "-s", name]
    if working_dir is not None:
        args.extend(["-c", str(working_dir)])
    if env:
        for key, value in env.items():
            args.extend(["-e", f"{key}={value}"])
    # claude --resume で既存セッションのコンテキストを引き継ぐ
    args.append(
        f"claude --resume {shlex.quote(claude_session_id)} --model sonnet; "
        f"tmux kill-session -t {shlex.quote(name)}"
    )
    await _run_tmux(*args)
```

### sessions/service.py への追加

```python
async def resume(db: aiosqlite.Connection, session_id: str) -> SessionResponse:
    """Resume a Claude Code session by creating a new session with --resume flag."""
    # 1. Get source session
    source_session = await session_repository.get_by_id(db, session_id)
    if source_session is None:
        raise SessionNotFound(session_id)

    # 2. Check claude_session_id exists
    claude_session_id = source_session.get("claude_session_id")
    if claude_session_id is None:
        raise SessionNotResumable(session_id)

    # 3. Get task and validate
    task_id = source_session["task_id"]
    task = await _task_service.get_task(db, task_id)

    if task.status not in (TaskStatus.todo, TaskStatus.in_progress):
        raise TaskNotDispatchable(task_id, task.status.value)

    # 4. Check no active session
    active_session = await session_repository.get_active_by_task(db, task_id)
    if active_session is not None:
        raise ActiveSessionExists(task_id, active_session["tmux_name"])

    # 5. Check tmux availability
    if not await tmux_gateway.is_available():
        raise TmuxCommandFailed("tmux is not available")

    # 6-8. Create new session record
    session_num = await session_repository.count_by_task(db, task_id)
    tmux_name = f"{task_id}-{session_num + 1}"
    new_session_id = str(uuid4())

    await session_repository.insert(
        db, new_session_id, task_id, tmux_name, "running",
        claude_session_id=claude_session_id,
    )

    # 9. Start tmux with claude --resume
    try:
        await tmux_gateway.new_session_with_resume(
            tmux_name,
            claude_session_id=claude_session_id,
            env={"TASK_ID": task_id, "SESSION_ID": new_session_id},
            working_dir=TASKBASE_DIR,
        )
    except Exception:
        await session_repository.update_status(db, new_session_id, "finished")
        raise

    # 10. Update task status if needed
    if task.status == TaskStatus.todo:
        await _task_service.update_task(
            db, task_id, TaskUpdate(status=TaskStatus.in_progress)
        )

    session = await session_repository.get_by_id(db, new_session_id)
    return SessionResponse(**session, tmux_alive=True)


async def _fetch_claude_session_id(task_id: str) -> str | None:
    """Fetch Claude Code session ID using -p / non-interactive mode.

    Runs `claude -p <prompt> --output-format json` and extracts session_id
    from the JSON response. This is the reliable 2-step approach that avoids
    filesystem scanning and works correctly with parallel sessions.

    Args:
        task_id: Task ID used to compose the initial prompt.

    Returns:
        Claude Code session UUID, or None if the fetch fails.
    """
    try:
        result = subprocess.run(
            [
                "claude", "-p",
                f"タスク {task_id} の作業を開始します。準備ができたら知らせてください。",
                "--output-format", "json",
            ],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            logger.warning("claude -p failed (returncode=%d): %s", result.returncode, result.stderr)
            return None
        data = json.loads(result.stdout)
        return data["session_id"]
    except Exception:
        logger.warning("Failed to fetch Claude session ID", exc_info=True)
        return None
```

### sessions/router.py への追加

```python
@router.post("/sessions/{session_id}/resume", status_code=201, response_model=SessionResponse)
async def resume_session(
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    return await service.resume(db, session_id)
```

### exceptions.py への追加

```python
class SessionNotResumable(TaskManagerError):
    status_code = 409
    error_code = "SESSION_NOT_RESUMABLE"

    def __init__(self, session_id: str):
        super().__init__(
            f"Session {session_id} has no Claude session ID recorded and cannot be resumed."
        )
```

## dispatch() への変更（セッション ID 取得の組み込み）

既存の `dispatch()` 関数で tmux セッション作成直後にセッション ID を取得し、`--resume` フラグ付きで起動する:

```python
async def dispatch(db, task_id):
    ...
    # 11. Create tmux session (既存)
    await tmux_gateway.new_session(tmux_name, env=env, working_dir=TASKBASE_DIR)

    # 11.5. Fetch Claude session ID via -p mode (新規追加)
    claude_session_id = await _fetch_claude_session_id(task_id)
    if claude_session_id:
        await session_repository.update_claude_session_id(db, session_id, claude_session_id)

    # 12. Send initial prompt (既存 or 変更)
    if claude_session_id:
        # --resume で起動してタスク MD を送信
        await tmux_gateway.send_text(
            tmux_name,
            f"claude --resume {shlex.quote(claude_session_id)} --model sonnet"
        )
        await asyncio.sleep(3)
        await tmux_gateway.send_text_via_buffer(tmux_name, task.body)
    else:
        # フォールバック: 通常起動
        await tmux_gateway.send_text_via_buffer(tmux_name, task.body)

    # 13. Update task status if needed
    ...
```

## フロントエンド変更

### SessionResponse 型の更新

`frontend/src/` 内の SessionResponse 型定義に `claude_session_id: string | null` を追加。

### タスクビュー左パネルへの「前回から再開」ボタン追加

タスクビュー左パネルのセッションリスト上部に配置:

表示条件:
- タスクのセッション履歴に `claude_session_id !== null` かつ `status === "stopped" || status === "finished"` のセッションが存在する
- かつ、アクティブな（running/suspended/stopped）セッションが存在しない

ボタン:
- 「新規セッション」ボタンと並べて「前回から再開」ボタンを表示
- クリック時: 最後に停止したセッション（最新の stopped/finished）を対象に `POST /api/sessions/{session_id}/resume` を呼び出す

### セッション履歴リストへの「再開」ボタン追加

各セッション行に条件付きで「再開」ボタンを表示:

表示条件:
- `session.claude_session_id !== null`
- `session.status === "stopped" || session.status === "finished"`
- タスクにアクティブなセッションが存在しない

ボタンクリック時（両方共通）:
- `POST /api/sessions/{session_id}/resume` を呼び出す
- 成功時: SWR キャッシュを無効化して一覧を更新
- エラー時: トースト通知でエラーメッセージを表示

## Error Handling

- **セッション ID 取得失敗**（`claude -p` タイムアウト・異常終了）: dispatch は正常完了し通常起動にフォールバック。`claude_session_id` は NULL のまま。WARNING ログ出力
- **resume 時の tmux 起動失敗**: dispatch と同様、DB 補償（status → finished）後に `TmuxCommandFailed` を raise
- **存在しない claude_session_id での resume**: Claude Code が `--resume` に無効な ID を渡された場合の挙動は Claude Code 側で処理される（新規セッションとして起動されるか、エラーになる）。tsugite 側では事前検証しない

## Security Considerations

- `claude_session_id` は UUID 形式だが、`shlex.quote()` でエスケープしてシェルインジェクションを防止
- `claude -p` の初期プロンプトに task_id を埋め込む際は文字列フォーマットのみ（シェル経由でないため subprocess インジェクションは非該当）
- resume API は認証不要（ローカルツールのため）

## テスト方針

### 単体テスト

- `test_service.py` への追加:
  - `resume()` 正常系: source セッションの claude_session_id を引き継いで新セッション作成
  - `resume()` エラー: claude_session_id が NULL → SessionNotResumable
  - `resume()` エラー: タスク状態が done → TaskNotDispatchable
  - `resume()` エラー: アクティブセッション存在 → ActiveSessionExists
  - `_fetch_claude_session_id()`: `subprocess.run` のモックテスト（正常系・returncode!=0・JSON パース失敗）
- `test_repository.py` への追加:
  - `update_claude_session_id()` の CRUD テスト
  - `insert()` に `claude_session_id` を渡した場合のテスト
- `test_tmux_gateway.py` への追加:
  - `new_session_with_resume()` のコマンド組み立てテスト

### 統合テスト

- `test_session_api.py` への追加:
  - `POST /sessions/{id}/resume` の正常系・エラー系テスト

### フロントエンドテスト

- 再開ボタンの表示条件テスト（claude_session_id の有無、ステータス条件）
