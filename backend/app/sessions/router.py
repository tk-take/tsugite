"""Session API endpoints."""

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
    return await service.dispatch(db, task_id)


@router.post("/sessions/{session_id}/finish", response_model=SessionResponse)
async def finish_session(
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    return await service.finish_session(db, session_id)


@router.post("/sessions/{session_id}/resume", response_model=SessionResponse)
async def resume_session(
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    return await service.resume(db, session_id)


@router.post("/sessions/create-task", status_code=201, response_model=SessionResponse)
async def create_task_session(
    body: CreateTaskSessionRequest,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    return await service.create_task_session(db, body)


@router.post("/sessions/{session_id}/update-meta")
async def update_meta(
    session_id: str,
    body: UpdateMetaRequest,
    db: aiosqlite.Connection = Depends(get_db),
) -> dict:
    return await service.update_meta(db, session_id, body)


@router.get(
    "/sessions/active-task-creation",
    response_model=SessionResponse | None,
)
async def get_active_task_creation_session(
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse | None:
    return await service.get_active_task_creation_session(db)


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(
    status: str | None = None,
    db: aiosqlite.Connection = Depends(get_db),
) -> list[SessionResponse]:
    return await service.list_sessions(db, status=status)


@router.get("/sessions/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> SessionResponse:
    return await service.get_session(db, session_id)


@router.get("/tasks/{task_id}/sessions", response_model=list[SessionResponse])
async def list_sessions_by_task(
    task_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> list[SessionResponse]:
    return await service.list_sessions_by_task(db, task_id)
