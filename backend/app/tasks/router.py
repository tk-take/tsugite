"""Task API endpoints."""

import aiosqlite
from fastapi import APIRouter, Depends

from app.dependencies import get_db, get_task_service
from app.tasks.schemas import (
    TaskCreate,
    TaskDetail,
    TaskStatus,
    TaskSummary,
    TaskUpdate,
)
from app.tasks.service import TaskService

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("/", status_code=201, response_model=TaskDetail)
async def create_task(
    body: TaskCreate,
    db: aiosqlite.Connection = Depends(get_db),
    service: TaskService = Depends(get_task_service),
) -> TaskDetail:
    return await service.create_task(db, body)


@router.get("/", response_model=list[TaskSummary])
async def list_tasks(
    status: TaskStatus | None = None,
    db: aiosqlite.Connection = Depends(get_db),
    service: TaskService = Depends(get_task_service),
) -> list[TaskSummary]:
    return await service.list_tasks(db, status)


@router.get("/{task_id}", response_model=TaskDetail)
async def get_task(
    task_id: str,
    db: aiosqlite.Connection = Depends(get_db),
    service: TaskService = Depends(get_task_service),
) -> TaskDetail:
    return await service.get_task(db, task_id)


@router.patch("/{task_id}", response_model=TaskSummary)
async def update_task(
    task_id: str,
    body: TaskUpdate,
    db: aiosqlite.Connection = Depends(get_db),
    service: TaskService = Depends(get_task_service),
) -> TaskSummary:
    return await service.update_task(db, task_id, body)
