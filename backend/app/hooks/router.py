"""Claude Code hooks連携APIエンドポイント。

Claude Codeの各イベント（Stop/Notification/UserPromptSubmit）を受信し、
セッションのステータス遷移・macOS通知・EventBus発行を行う。
service層を設けず、既存のrepositoryとnotifierを直接呼ぶ薄いRouter。
"""

import logging
from datetime import UTC, datetime

import aiosqlite
from fastapi import APIRouter, Depends

from app.dependencies import get_db
from app.event_bus import SessionStatusChanged, TaskCreated, event_bus
from app.hooks import notifier
from app.hooks.schemas import HookRequest, HookResponse, TaskCreatedRequest
from app.sessions import repository as session_repository
from app.tasks import repository as task_repository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/hooks", tags=["hooks"])


async def _process_hook(
    db: aiosqlite.Connection,
    session_id: str,
    new_status: str,
    notify: bool = False,
) -> HookResponse:
    """hookの共通処理。ステータス遷移・通知・イベント発行を行う。冪等性を保証。"""
    session = await session_repository.get_by_id(db, session_id)
    if session is None:
        logger.warning("Hook received for unknown session: %s", session_id)
        return HookResponse(status="ok")

    if session["status"] == new_status:
        return HookResponse(status="ok")

    ended_at = (
        datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
        if new_status == "finished"
        else None
    )
    await session_repository.update_status(
        db, session_id, new_status, ended_at=ended_at
    )

    if notify and session["task_id"] is not None:
        task = await task_repository.get_by_id(db, session["task_id"])
        task_title = task["title"] if task else session["task_id"]
        await notifier.send_macos_notification(
            task_title, session["tmux_name"], status=new_status
        )

    await event_bus.publish(
        SessionStatusChanged(
            session_id=session_id,
            task_id=session["task_id"] or "",
            new_status=new_status,
        )
    )

    return HookResponse(status="ok")


@router.post("/stop")
async def hook_stop(
    body: HookRequest,
    db: aiosqlite.Connection = Depends(get_db),
) -> HookResponse:
    """Claude Code Stopイベント: セッションをstoppedに遷移し、通知を送信する。"""
    return await _process_hook(db, body.session_id, "stopped", notify=True)


@router.post("/notification")
async def hook_notification(
    body: HookRequest,
    db: aiosqlite.Connection = Depends(get_db),
) -> HookResponse:
    """Notificationイベント: セッションをsuspendedに遷移し、通知を送信する。"""
    return await _process_hook(db, body.session_id, "suspended", notify=True)


@router.post("/user-prompt-submit")
async def hook_user_prompt_submit(
    body: HookRequest,
    db: aiosqlite.Connection = Depends(get_db),
) -> HookResponse:
    """UserPromptSubmitイベント: セッションをrunningに遷移する（通知なし）。"""
    return await _process_hook(db, body.session_id, "running")


@router.post("/task-created")
async def hook_task_created(
    body: TaskCreatedRequest,
    db: aiosqlite.Connection = Depends(get_db),
) -> HookResponse:
    """タスク作成完了hook: セッションにtask_idを紐付け、task_createdイベントを発火する。"""
    # 1. セッション存在確認
    session = await session_repository.get_by_id(db, body.session_id)
    if session is None:
        logger.warning("task-created hook: unknown session %s", body.session_id)
        return HookResponse(status="ok")

    # 2. タスク存在確認
    task = await task_repository.get_by_id(db, body.task_id)
    if task is None:
        logger.warning("task-created hook: unknown task %s", body.task_id)
        return HookResponse(status="error")

    # 3. セッションにtask_idを紐付け
    await session_repository.update_task_id(db, body.session_id, body.task_id)

    # 4. task_createdイベントを発火
    await event_bus.publish(
        TaskCreated(
            task_id=body.task_id,
            session_id=body.session_id,
        )
    )

    return HookResponse(status="ok")
