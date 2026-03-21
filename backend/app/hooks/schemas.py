"""hooks APIのPydanticモデル。"""

from pydantic import BaseModel


class HookRequest(BaseModel):
    """Claude Code hooksからのWebhookリクエスト（Stop/Notification/UserPromptSubmit共通）。"""

    session_id: str


class TaskCreatedRequest(BaseModel):
    """タスク作成完了hookのリクエスト。"""

    session_id: str
    task_id: str


class HookResponse(BaseModel):
    """Webhookレスポンス。"""

    status: str = "ok"
