"""Pydantic models for sessions."""

from enum import StrEnum

from pydantic import BaseModel


class SessionStatus(StrEnum):
    running = "running"
    suspended = "suspended"
    stopped = "stopped"
    finished = "finished"


class CreateTaskSessionRequest(BaseModel):
    """Request to create a task creation session."""

    initial_prompt: str = ""
    priority: str = "medium"
    project_id: str | None = None


class UpdateMetaRequest(BaseModel):
    """Request to update session metadata (priority/project)."""

    priority: str | None = None
    project_id: str | None = None


class SessionResponse(BaseModel):
    """セッション情報"""

    id: str
    task_id: str | None = None
    tmux_name: str
    started_at: str
    ended_at: str | None = None
    status: SessionStatus
    status_changed_at: str | None = None
    tmux_alive: bool = False
    claude_session_id: str | None = None
