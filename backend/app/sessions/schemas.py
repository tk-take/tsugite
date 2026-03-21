"""セッションのPydanticモデル。"""

from enum import StrEnum

from pydantic import BaseModel


class SessionStatus(StrEnum):
    """セッションの状態遷移: running → suspended/stopped → finished"""

    running = "running"
    suspended = "suspended"
    stopped = "stopped"
    finished = "finished"


class CreateTaskSessionRequest(BaseModel):
    """タスク作成セッション起動リクエスト。"""

    initial_prompt: str = ""
    priority: str = "medium"
    project_id: str | None = None


class UpdateMetaRequest(BaseModel):
    """セッションメタデータ（優先度・プロジェクト）更新リクエスト。"""

    priority: str | None = None
    project_id: str | None = None


class SessionResponse(BaseModel):
    """セッション情報のレスポンス。tmux_aliveはtmuxの実際の生存状態を表す。"""

    id: str
    task_id: str | None = None
    tmux_name: str
    started_at: str
    ended_at: str | None = None
    status: SessionStatus
    status_changed_at: str | None = None
    tmux_alive: bool = False
    claude_session_id: str | None = None
