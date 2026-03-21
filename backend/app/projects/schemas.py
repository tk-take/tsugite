"""プロジェクトのPydanticモデル。"""

from pydantic import BaseModel


class Project(BaseModel):
    """プロジェクト情報。_projects.mdから読み取ったデータに対応する。"""

    id: str
    name: str
    description: str = ""
