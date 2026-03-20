"""Pydantic models for sessions."""

from enum import StrEnum

from pydantic import BaseModel


class SessionStatus(StrEnum):
    running = "running"
    suspended = "suspended"
    stopped = "stopped"
    finished = "finished"


class SessionResponse(BaseModel):
    """セッション情報"""

    id: str
    task_id: str
    tmux_name: str
    started_at: str
    ended_at: str | None = None
    status: SessionStatus
    status_changed_at: str | None = None
    tmux_alive: bool = False
    claude_session_id: str | None = None
