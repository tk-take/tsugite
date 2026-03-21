"""ファイル操作のPydanticモデル。"""

from pydantic import BaseModel


class FileResponse(BaseModel):
    """ファイル取得APIのレスポンス。"""

    path: str
    content: str
