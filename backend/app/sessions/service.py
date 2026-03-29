"""セッションのビジネスロジック。

dispatch（新規セッション起動）、resume（再開）、finish（終了）、
タスク作成セッション、tmux生存確認・自動修復などを提供する。
RepositoryとGateway（tmux）を組み合わせてワークフローを実現する。
"""

import asyncio
import logging
import os
from datetime import UTC, datetime
from uuid import uuid4

import aiosqlite

from app.config import TASKBASE_DIR
from app.exceptions import (
    ActiveSessionExists,
    MdFileNotFound,
    SessionNotFound,
    SessionNotResumable,
    TaskNotDispatchable,
    TmuxCommandFailed,
)
from app.sessions import repository as session_repository
from app.sessions import tmux_gateway
from app.sessions.schemas import (
    CreateTaskSessionRequest,
    SessionResponse,
    SessionStatus,
    SessionType,
    UpdateMetaRequest,
)
from app.tasks.schemas import TaskStatus, TaskUpdate
from app.tasks.service import TaskService

logger = logging.getLogger(__name__)

_task_service = TaskService()  # タスクサービスのインスタンス（直接import利用）


async def dispatch(db: aiosqlite.Connection, task_id: str) -> SessionResponse:
    """タスクに対して新規セッションをdispatchする。

    tmuxセッションを作成し、Claude Codeを--session-id付きで起動し、
    タスクMDの内容を初回プロンプトとして送信する。
    """
    # 1. Get task (raises TaskNotFound if missing)
    task = await _task_service.get_task(db, task_id)

    # 2. Check dispatchable status
    if task.status not in (TaskStatus.todo, TaskStatus.in_progress):
        raise TaskNotDispatchable(task_id, task.status.value)

    # 3. Check MD file exists
    if task.md_missing:
        raise MdFileNotFound(task.md_path)

    # 4. Check no active session exists
    active_session = await session_repository.get_active_by_task(db, task_id)
    if active_session is not None:
        raise ActiveSessionExists(task_id, active_session["tmux_name"])

    # 5. Check tmux availability
    if not await tmux_gateway.is_available():
        raise TmuxCommandFailed("tmux is not available")

    # 6. Determine session number
    session_num = await session_repository.count_by_task(db, task_id)

    # 7. Build tmux name
    tmux_name = f"{task_id}-{session_num + 1}"

    # 8. Generate session ID
    session_id = str(uuid4())

    # 9. Generate Claude session ID and insert session record
    claude_session_id = str(uuid4())
    await session_repository.insert(
        db,
        session_id,
        task_id,
        tmux_name,
        "running",
        claude_session_id=claude_session_id,
    )

    # 10. Start tmux session with --session-id flag
    api_port = os.environ.get("TSUGITE_API_PORT", "8000")
    try:
        await tmux_gateway.new_session(
            tmux_name,
            env={
                "TASK_ID": task_id,
                "SESSION_ID": session_id,
                "TSUGITE_API_PORT": api_port,
            },
            working_dir=TASKBASE_DIR,
            claude_session_id=claude_session_id,
        )
    except Exception:
        # 11. Compensate on tmux failure
        await session_repository.update_status(db, session_id, "finished")
        raise

    # 12. Wait for Claude Code to become ready (polls capture-pane for prompt)
    await tmux_gateway.wait_for_ready(tmux_name)

    # 13. Read task-executor skill and inject directly into prompt
    skill_path = TASKBASE_DIR / ".claude" / "skills" / "task-executor.md"
    try:
        skill_content = skill_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        skill_content = ""
        logger.warning("task-executor skill not found at %s", skill_path)

    prompt = (
        f"{skill_content}\n\n"
        f"タスクID: {task_id}\n"
        f"タスクファイル: tasks/{task_id}.md\n\n"
        f"## タスク内容\n\n{task.body}"
    )
    await tmux_gateway.send_text_via_buffer(tmux_name, prompt)

    # 14. Update task status if needed
    if task.status == TaskStatus.todo:
        await _task_service.update_task(
            db, task_id, TaskUpdate(status=TaskStatus.in_progress)
        )

    # 15. Return session response
    session = await session_repository.get_by_id(db, session_id)
    return SessionResponse(**session, tmux_alive=True)  # type: ignore[arg-type]


async def resume(db: aiosqlite.Connection, session_id: str) -> SessionResponse:
    """既存セッションのClaude Code会話コンテキストを引き継いで再開する。"""
    # 1. Get source session
    source_session = await session_repository.get_by_id(db, session_id)
    if source_session is None:
        raise SessionNotFound(session_id)

    # 2. Check claude_session_id exists
    claude_session_id = source_session.get("claude_session_id")
    if claude_session_id is None:
        raise SessionNotResumable(session_id)

    # 3. Get task and validate (skip for free sessions)
    task_id = source_session["task_id"]
    task = None
    if task_id is not None:
        # タスク紐づきセッション: 従来のタスク検証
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

    # 6. Reactivate the existing session record
    tmux_name = source_session["tmux_name"]
    await session_repository.reactivate(db, session_id)

    # 7. Start tmux with claude --resume
    api_port = os.environ.get("TSUGITE_API_PORT", "8000")
    env: dict[str, str] = {"SESSION_ID": session_id, "TSUGITE_API_PORT": api_port}
    if task_id is not None:
        env["TASK_ID"] = task_id
    try:
        await tmux_gateway.new_session_with_resume(
            tmux_name,
            claude_session_id=claude_session_id,
            env=env,
            working_dir=TASKBASE_DIR,
        )
    except Exception:
        await session_repository.update_status(db, session_id, "finished")
        raise

    # 8. Update task status if needed
    if task is not None and task.status == TaskStatus.todo:
        await _task_service.update_task(
            db, task_id, TaskUpdate(status=TaskStatus.in_progress)
        )

    session = await session_repository.get_by_id(db, session_id)
    return SessionResponse(**session, tmux_alive=True)  # type: ignore[arg-type]


async def finish_session(db: aiosqlite.Connection, session_id: str) -> SessionResponse:
    """セッションを手動終了する。

    tmuxセッションが生存していれば kill し、DBをfinishedに更新する。
    既にfinishedの場合はそのまま返す。tasks.statusは変更しない。
    """
    session = await session_repository.get_by_id(db, session_id)
    if session is None:
        raise SessionNotFound(session_id)

    # Already finished — return as-is
    if session["status"] == SessionStatus.finished.value:
        return SessionResponse(**session, tmux_alive=False)

    # Kill tmux session if alive (ignore errors if already gone)
    try:
        if await tmux_gateway.has_session(session["tmux_name"]):
            await tmux_gateway.kill_session(session["tmux_name"])
    except Exception:
        logger.warning(
            "Failed to kill tmux session %s, proceeding with DB update",
            session["tmux_name"],
        )

    # Update DB status to finished
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
    updated = await session_repository.update_status(
        db, session_id, "finished", ended_at=now
    )
    return SessionResponse(**updated, tmux_alive=False)  # type: ignore[arg-type]


async def get_session(db: aiosqlite.Connection, session_id: str) -> SessionResponse:
    """IDでセッションを取得する。tmux生存確認と自動修復を含む。"""
    session = await session_repository.get_by_id(db, session_id)
    if session is None:
        raise SessionNotFound(session_id)
    return await _check_tmux_alive(db, session)


async def list_sessions(
    db: aiosqlite.Connection, status: str | None = None
) -> list[SessionResponse]:
    """全セッション一覧を取得する。各セッションのtmux生存確認付き。"""
    sessions = await session_repository.get_all(db, status=status)
    return [await _check_tmux_alive(db, s) for s in sessions]


async def list_sessions_by_task(
    db: aiosqlite.Connection, task_id: str
) -> list[SessionResponse]:
    """タスクに紐づく全セッションを取得する。tmux生存確認付き。"""
    # Verify task exists (raises TaskNotFound if not)
    await _task_service.get_task(db, task_id)
    sessions = await session_repository.get_by_task_id(db, task_id)
    return [await _check_tmux_alive(db, s) for s in sessions]


async def _check_tmux_alive(db: aiosqlite.Connection, session: dict) -> SessionResponse:
    """tmuxセッションの生存確認と消失時の自動修復を行う。

    finishedセッションはチェック不要（tmux_alive=False固定）。
    running/suspended/stoppedでtmux消失時はfinishedに自動修復する。
    """
    if session["status"] in (
        SessionStatus.running.value,
        SessionStatus.suspended.value,
        SessionStatus.stopped.value,
    ):
        alive = await tmux_gateway.has_session(session["tmux_name"])
        if not alive:
            await _repair_lost_session(db, session)
            # Re-read session after repair
            session = await session_repository.get_by_id(db, session["id"])  # type: ignore[assignment]
            return SessionResponse(**session, tmux_alive=False)  # type: ignore[arg-type]
        return SessionResponse(**session, tmux_alive=True)

    # finished sessions
    return SessionResponse(**session, tmux_alive=False)


async def _repair_lost_session(db: aiosqlite.Connection, session: dict) -> None:
    """tmuxセッション消失時の自動修復。sessions.statusのみfinishedに更新する。

    tasks.statusは変更しない（タスク状態はユーザーが手動管理するため）。
    """
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
    await session_repository.update_status(db, session["id"], "finished", ended_at=now)
    logger.warning(
        "tmux session lost: %s, auto-repaired session %s to finished",
        session["tmux_name"],
        session["id"],
    )


async def get_active_task_creation_session(
    db: aiosqlite.Connection,
) -> SessionResponse | None:
    """アクティブなタスク作成セッションがあれば返す。tmux消失時はNone。"""
    session = await session_repository.get_active_task_creation_session(db)
    if session is None:
        return None
    alive = await tmux_gateway.has_session(session["tmux_name"])
    if not alive:
        await _repair_lost_session(db, session)
        return None
    return SessionResponse(**session, tmux_alive=True)


async def create_task_session(
    db: aiosqlite.Connection, request: CreateTaskSessionRequest
) -> SessionResponse:
    """タスク作成専用セッションを起動する（task_id=NULL）。

    Claude Codeに/project:task-creatorスキルを付与してAI対話でタスクを作成する。
    """
    # 1. Check tmux availability
    if not await tmux_gateway.is_available():
        raise TmuxCommandFailed("tmux is not available")

    # 2. Generate IDs
    claude_session_id = str(uuid4())
    session_id = str(uuid4())

    # 3. Determine tmux_name
    max_num = await session_repository.max_task_creation_number(db)
    tmux_name = f"task-create-{max_num + 1}"

    # 4. Insert session with task_id=NULL
    await session_repository.insert(
        db,
        session_id,
        None,  # task_id = NULL
        tmux_name,
        "running",
        claude_session_id=claude_session_id,
        session_type=SessionType.create_task,
    )

    # 5. Build environment variables
    api_port = os.environ.get("TSUGITE_API_PORT", "8000")
    env = {
        "SESSION_ID": session_id,
        "TASK_PRIORITY": request.priority,
        "TASK_PROJECT": request.project_id or "",
        "TSUGITE_API_PORT": api_port,
    }

    # 6. Start tmux session
    try:
        await tmux_gateway.new_session(
            tmux_name,
            env=env,
            working_dir=TASKBASE_DIR,
            claude_session_id=claude_session_id,
        )
    except Exception:
        await session_repository.update_status(db, session_id, "finished")
        raise

    # 7. Schedule prompt delivery as a background task
    asyncio.create_task(
        _deliver_task_creator_prompt(tmux_name, request.initial_prompt or "")
    )

    # 8. Return session response immediately (don't block on wait_for_ready)
    session = await session_repository.get_by_id(db, session_id)
    return SessionResponse(**session, tmux_alive=True)  # type: ignore[arg-type]


async def _deliver_task_creator_prompt(tmux_name: str, initial_prompt: str) -> None:
    """バックグラウンドタスク: Claude Codeの準備完了を待ってプロンプトを送信する。"""
    try:
        await tmux_gateway.wait_for_ready(tmux_name)

        # Build prompt: instruct Claude to read the skill file + user's request
        parts = [
            "まず .claude/skills/task-creator.md を Read ツールで読み込み、"
            "その指示に従ってタスクを作成してください。",
        ]
        if initial_prompt:
            parts.append(f"\n## ユーザーからの指示\n\n{initial_prompt}")

        await tmux_gateway.send_text_via_buffer(tmux_name, "\n".join(parts))
    except Exception:
        logger.warning(
            "Failed to deliver prompt to task creation session: %s", tmux_name
        )


async def create_free_session(db: aiosqlite.Connection) -> SessionResponse:
    """フリーセッションを起動する（タスクに紐づかない素のClaude Code）。"""
    # 1. Check tmux availability
    if not await tmux_gateway.is_available():
        raise TmuxCommandFailed("tmux is not available")

    # 2. Generate IDs
    claude_session_id = str(uuid4())
    session_id = str(uuid4())

    # 3. Determine tmux_name
    max_num = await session_repository.max_free_session_number(db)
    tmux_name = f"free-{max_num + 1}"

    # 4. Insert session
    await session_repository.insert(
        db,
        session_id,
        None,  # task_id = NULL
        tmux_name,
        "running",
        claude_session_id=claude_session_id,
        session_type=SessionType.free,
    )

    # 5. Build environment variables (no TASK_ID)
    api_port = os.environ.get("TSUGITE_API_PORT", "8000")
    env = {
        "SESSION_ID": session_id,
        "TSUGITE_API_PORT": api_port,
    }

    # 6. Start tmux session
    try:
        await tmux_gateway.new_session(
            tmux_name,
            env=env,
            working_dir=TASKBASE_DIR,
            claude_session_id=claude_session_id,
        )
    except Exception:
        await session_repository.update_status(db, session_id, "finished")
        raise

    # 7. Return session response (no wait_for_ready needed)
    session = await session_repository.get_by_id(db, session_id)
    return SessionResponse(**session, tmux_alive=True)  # type: ignore[arg-type]


async def list_free_sessions(
    db: aiosqlite.Connection,
) -> list[SessionResponse]:
    """フリーセッション一覧を取得する。tmux生存確認付き。"""
    sessions = await session_repository.get_free_sessions(db)
    return [await _check_tmux_alive(db, s) for s in sessions]


async def update_meta(
    db: aiosqlite.Connection, session_id: str, request: UpdateMetaRequest
) -> dict:
    """tmux環境変数経由でセッションのメタデータ（優先度・プロジェクト）を更新する。"""
    session = await session_repository.get_by_id(db, session_id)
    if session is None:
        raise SessionNotFound(session_id)

    tmux_name = session["tmux_name"]
    messages = []

    if request.priority is not None:
        await tmux_gateway.set_environment(tmux_name, "TASK_PRIORITY", request.priority)
        messages.append(f"優先度が {request.priority} に変更されました")

    if request.project_id is not None:
        await tmux_gateway.set_environment(
            tmux_name, "TASK_PROJECT", request.project_id
        )
        messages.append(f"プロジェクトが {request.project_id} に変更されました")

    # Send notification message to Claude Code session
    if messages:
        msg = "。".join(messages) + "。"
        await tmux_gateway.send_text_via_buffer(tmux_name, msg)

    return {"updated": True}
