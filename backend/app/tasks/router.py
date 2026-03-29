"""タスクCRUD APIエンドポイント。

タスクの作成・一覧取得・詳細取得・更新のルーティングを提供する。
ビジネスロジックはTaskServiceに委譲し、Router層はHTTP入出力のみ担当。
"""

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


@router.post("", status_code=201, response_model=TaskDetail)
async def create_task(
    body: TaskCreate,
    db: aiosqlite.Connection = Depends(get_db),
    service: TaskService = Depends(get_task_service),
) -> TaskDetail:
    """タスクを新規作成し、MDファイルとDBレコードを生成する。"""
    return await service.create_task(db, body)


@router.get("", response_model=list[TaskSummary])
async def list_tasks(
    status: TaskStatus | None = None,
    db: aiosqlite.Connection = Depends(get_db),
    service: TaskService = Depends(get_task_service),
) -> list[TaskSummary]:
    """タスク一覧を取得する。statusでフィルタ可能。"""
    return await service.list_tasks(db, status)


@router.get("/{task_id}", response_model=TaskDetail)
async def get_task(
    task_id: str,
    db: aiosqlite.Connection = Depends(get_db),
    service: TaskService = Depends(get_task_service),
) -> TaskDetail:
    """タスク詳細を取得する。MDファイルのbodyを含む。"""
    return await service.get_task(db, task_id)


@router.post("/{task_id}/archive", response_model=TaskSummary)
async def archive_task(
    task_id: str,
    db: aiosqlite.Connection = Depends(get_db),
    service: TaskService = Depends(get_task_service),
) -> TaskSummary:
    """タスクをアーカイブする。MDファイルをarchive/ディレクトリに移動し、statusをarchiveに更新する。"""
    return await service.archive_task(db, task_id)


@router.patch("/{task_id}", response_model=TaskSummary)
async def update_task(
    task_id: str,
    body: TaskUpdate,
    db: aiosqlite.Connection = Depends(get_db),
    service: TaskService = Depends(get_task_service),
) -> TaskSummary:
    """タスクのstatus/priority/project_idを部分更新する。"""
    return await service.update_task(db, task_id, body)
