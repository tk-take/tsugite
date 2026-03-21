"""プロジェクトサービス: _projects.mdからプロジェクト一覧を読み取る。

プロジェクトはDBテーブルではなくYAMLファイルで管理する。
頻繁に変わるものではなく数も少ないため、ファイルベースで十分。
"""

from pathlib import Path

import yaml

from app.config import TASKBASE_DIR


def list_projects() -> list[dict]:
    """_projects.mdからプロジェクト一覧を読み取る。ファイル不在時は空リスト。"""
    projects_file = Path(TASKBASE_DIR) / "projects" / "_projects.md"
    if not projects_file.exists():
        return []

    content = projects_file.read_text(encoding="utf-8")
    data = yaml.safe_load(content)
    if not data or "projects" not in data:
        return []

    return data["projects"]


def get_project_ids() -> set[str]:
    """有効なプロジェクトIDの集合を返す。"""
    return {p["id"] for p in list_projects()}


def validate_project_id(project_id: str) -> bool:
    """指定されたプロジェクトIDが_projects.mdに存在するか検証する。"""
    return project_id in get_project_ids()
