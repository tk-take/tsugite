"""ファイル取得APIエンドポイント。

taskbase配下のファイルを相対パスで指定して内容を取得する。
フロントエンドからタスクMDファイル等を読み取る用途。
"""

from fastapi import APIRouter, Depends, Query

from app.dependencies import get_file_service
from app.files.schemas import FileResponse, FileTreeEntry
from app.files.service import FileService

router = APIRouter(prefix="/files", tags=["files"])


@router.get("/tree", response_model=list[FileTreeEntry])
async def get_file_tree(
    path: str | None = Query(
        None, description="taskbase内の相対パス（省略時はルート）"
    ),
    service: FileService = Depends(get_file_service),
) -> list[FileTreeEntry]:
    """taskbase内の指定ディレクトリの内容を一覧する。"""
    entries = service.list_directory(path)
    return [FileTreeEntry(**e) for e in entries]


@router.get("/", response_model=FileResponse)
async def get_file(
    path: str = Query(..., description="taskbase内の相対パス"),
    service: FileService = Depends(get_file_service),
) -> FileResponse:
    """taskbase内の指定パスのファイル内容を返す。"""
    result = service.read_file(path)
    return FileResponse(**result)
