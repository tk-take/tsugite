"""Project service - reads project list from _projects.md."""

from pathlib import Path

import yaml

from app.config import TASKBASE_DIR


def list_projects() -> list[dict]:
    """Read project list from _projects.md.

    Returns empty list if file doesn't exist.
    """
    projects_file = Path(TASKBASE_DIR) / "projects" / "_projects.md"
    if not projects_file.exists():
        return []

    content = projects_file.read_text(encoding="utf-8")
    data = yaml.safe_load(content)
    if not data or "projects" not in data:
        return []

    return data["projects"]


def get_project_ids() -> set[str]:
    """Get set of valid project IDs."""
    return {p["id"] for p in list_projects()}


def validate_project_id(project_id: str) -> bool:
    """Check if a project ID exists in _projects.md."""
    return project_id in get_project_ids()
