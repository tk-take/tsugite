"""Pydantic models for hooks."""

from pydantic import BaseModel


class HookRequest(BaseModel):
    """Webhook request from Claude Code hooks."""

    session_id: str


class TaskCreatedRequest(BaseModel):
    """Request for task-created hook."""

    session_id: str
    task_id: str


class HookResponse(BaseModel):
    """Webhook response."""

    status: str = "ok"
