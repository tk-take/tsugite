"""ファイル操作のPydanticモデル。"""

from typing import Literal

from pydantic import BaseModel


class FileResponse(BaseModel):
    """ファイル取得APIのレスポンス。"""

    path: str
    content: str


class FileTreeEntry(BaseModel):
    """ディレクトリ一覧の各エントリ。"""

    name: str
    type: Literal["file", "directory"]
    path: str
