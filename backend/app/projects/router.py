"""プロジェクト一覧APIエンドポイント。

taskbase/projects/_projects.md からプロジェクト情報を読み取って返す。
プロジェクトの作成・更新・削除はAPI経由では行わず、ファイル手動編集で行う。
"""

from fastapi import APIRouter

from app.projects import service

router = APIRouter(tags=["projects"])


@router.get("/projects")
async def list_projects():
    """プロジェクト一覧を返す。_projects.mdが存在しない場合は空配列。"""
    return service.list_projects()
