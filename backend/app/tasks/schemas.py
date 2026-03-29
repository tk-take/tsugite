"""タスク関連のPydanticモデル定義。

ステータス・優先度のenum、リクエスト/レスポンスのスキーマを定義する。
"""

from enum import StrEnum

from pydantic import BaseModel, field_validator


class TaskStatus(StrEnum):
    """タスクのステータス。Kanbanレーンに対応する。"""

    backlog = "backlog"
    todo = "todo"
    in_progress = "in_progress"
    waiting = "waiting"
    done = "done"
    archive = "archive"


class TaskPriority(StrEnum):
    """タスクの優先度。"""

    low = "low"
    medium = "medium"
    high = "high"


class TaskCreate(BaseModel):
    """タスク作成リクエスト。"""

    title: str
    body: str = ""
    priority: TaskPriority = TaskPriority.medium
    tags: list[str] = []
    project_id: str | None = None

    @field_validator("project_id", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: str | None) -> str | None:
        """空文字をNoneに変換する（フロントエンドから空文字が送られるケースの対策）。"""
        return v if v else None


class TaskUpdate(BaseModel):
    """タスク部分更新リクエスト。全フィールド任意。"""

    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    project_id: str | None = None

    @field_validator("project_id", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: str | None) -> str | None:
        """空文字をNoneに変換する。"""
        return v if v else None


class TaskSummary(BaseModel):
    """一覧用レスポンス（bodyなし）。"""

    id: str
    title: str
    status: TaskStatus
    priority: TaskPriority
    tags: list[str]
    created_at: str
    updated_at: str
    completed_at: str | None = None
    md_path: str
    md_relative_path: str | None = None
    md_missing: bool = False
    project_id: str | None = None


class LinkItem(BaseModel):
    """タスクに紐づくリンク。URLまたはローカルMDファイルパス。"""

    label: str
    href: str


class TaskDetail(TaskSummary):
    """詳細用レスポンス（MDファイルのbody含む）。"""

    body: str = ""
    links: list[LinkItem] = []
