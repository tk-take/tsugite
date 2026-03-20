"""Pydantic models for tasks."""

from enum import StrEnum

from pydantic import BaseModel, field_validator


class TaskStatus(StrEnum):
    backlog = "backlog"
    todo = "todo"
    in_progress = "in_progress"
    waiting = "waiting"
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

    @field_validator("project_id", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: str | None) -> str | None:
        return v if v else None


class TaskUpdate(BaseModel):
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    project_id: str | None = None

    @field_validator("project_id", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: str | None) -> str | None:
        return v if v else None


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
