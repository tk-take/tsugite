"""セッションAPIエンドポイント。

dispatch（tmux+Claude Code起動）、resume（再開）、finish（終了）、
タスク作成セッション、セッション一覧取得などのルーティングを提供する。
"""

import aiosqlite
from fastapi import APIRouter, Depends

from app.dependencies import get_db
from app.sessions import service
from app.sessions.schemas import (
    CreateTaskSessionRequest,
    SessionResponse,
    UpdateMetaRequest,
)

router = APIRouter(tags=["sessions"])


@router.post(
    "/tasks/{task_id}/dispatch", status_code=201, response_model=SessionResponse
)
async def dispatch_task(
    task_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    """タスクに対して新規セッションを作成し、tmux+Claude Codeを起動する。"""
    return await service.dispatch(db, task_id)


@router.post("/sessions/{session_id}/finish", response_model=SessionResponse)
async def finish_session(
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    """セッションを手動終了する。tmuxセッションも終了する。"""
    return await service.finish_session(db, session_id)


@router.post("/sessions/{session_id}/resume", response_model=SessionResponse)
async def resume_session(
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    """Claude Codeの会話コンテキストを引き継いでセッションを再開する。"""
    return await service.resume(db, session_id)


@router.post("/sessions/free", status_code=201, response_model=SessionResponse)
async def create_free_session(
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    """フリーセッション（タスクに紐づかないClaude Code）を起動する。"""
    return await service.create_free_session(db)


@router.get("/sessions/free", response_model=list[SessionResponse])
async def list_free_sessions(
    db: aiosqlite.Connection = Depends(get_db),
) -> list[SessionResponse]:
    """フリーセッション一覧を取得する。"""
    return await service.list_free_sessions(db)


@router.post("/sessions/create-task", status_code=201, response_model=SessionResponse)
async def create_task_session(
    body: CreateTaskSessionRequest,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    """タスク作成専用のClaude Codeセッションを起動する（task_id=NULL）。"""
    return await service.create_task_session(db, body)


@router.post("/sessions/{session_id}/update-meta")
async def update_meta(
    session_id: str,
    body: UpdateMetaRequest,
    db: aiosqlite.Connection = Depends(get_db),
) -> dict:
    """タスク作成セッションの優先度・プロジェクトを変更する。"""
    return await service.update_meta(db, session_id, body)


@router.get(
    "/sessions/active-task-creation",
    response_model=SessionResponse | None,
)
async def get_active_task_creation_session(
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse | None:
    """アクティブなタスク作成セッションがあれば返す。"""
    return await service.get_active_task_creation_session(db)


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(
    status: str | None = None,
    db: aiosqlite.Connection = Depends(get_db),
) -> list[SessionResponse]:
    """全セッション一覧を取得する。tmux生存確認付き。"""
    return await service.list_sessions(db, status=status)


@router.get("/sessions/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    """セッション詳細を取得する。tmux消失時は自動修復する。"""
    return await service.get_session(db, session_id)


@router.get("/tasks/{task_id}/sessions", response_model=list[SessionResponse])
async def list_sessions_by_task(
    task_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> list[SessionResponse]:
    """タスクに紐づくセッション履歴を取得する。"""
    return await service.list_sessions_by_task(db, task_id)
