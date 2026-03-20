"""Markdown file store for task instructions."""

from datetime import date
from pathlib import Path

import frontmatter


def create(
    tasks_dir: Path,
    *,
    id: str,
    title: str,
    priority: str = "medium",
    tags: list[str] | None = None,
    body: str = "",
    project: str | None = None,
) -> Path:
    """Create an MD file with frontmatter and return its path."""
    tasks_dir.mkdir(parents=True, exist_ok=True)
    md_path = tasks_dir / f"{id}.md"

    post = frontmatter.Post(body)
    post.metadata["id"] = id
    post.metadata["title"] = title
    post.metadata["priority"] = priority
    post.metadata["tags"] = tags or []
    post.metadata["created"] = date.today().isoformat()
    if project is not None:
        post.metadata["project"] = project

    md_path.write_text(frontmatter.dumps(post), encoding="utf-8")
    return md_path


def read_frontmatter(md_path: str | Path) -> dict | None:
    """Read only frontmatter from an MD file. Returns None if file missing."""
    path = Path(md_path).expanduser()
    if not path.exists():
        return None
    post = frontmatter.load(path)
    return dict(post.metadata)


def read_full(md_path: str | Path) -> dict | None:
    """Read frontmatter + body from an MD file. Returns None if file missing."""
    path = Path(md_path).expanduser()
    if not path.exists():
        return None
    post = frontmatter.load(path)
    return {**dict(post.metadata), "body": post.content}


def exists(md_path: str | Path) -> bool:
    """Check if an MD file exists."""
    return Path(md_path).expanduser().exists()


def delete(md_path: str | Path) -> bool:
    """Delete an MD file. Returns True if deleted, False if not found."""
    path = Path(md_path).expanduser()
    if path.exists():
        path.unlink()
        return True
    return False
