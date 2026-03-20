"""Pydantic models for tasks."""

from enum import StrEnum

from pydantic import BaseModel


class TaskStatus(StrEnum):
    backlog = "backlog"
    todo = "todo"
    in_progress = "in_progress"
    done = "done"
    archive = "archive"


class TaskPriority(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class TaskCreate(BaseModel):
    title: str
    body: str = ""
    priority: TaskPriority = TaskPriority.medium
    tags: list[str] = []
    project_id: str | None = None


class TaskUpdate(BaseModel):
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    project_id: str | None = None


class TaskSummary(BaseModel):
    """List view (no body)."""

    id: str
    title: str
    status: TaskStatus
    priority: TaskPriority
    tags: list[str]
    created_at: str
    updated_at: str
    md_path: str
    md_relative_path: str | None = None
    md_missing: bool = False
    project_id: str | None = None


class TaskDetail(TaskSummary):
    """Detail view (includes body)."""

    body: str = ""
