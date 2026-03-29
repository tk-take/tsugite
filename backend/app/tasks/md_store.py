"""タスク指示書MDファイルの読み書き。

python-frontmatterを使い、YAML frontmatter付きのMarkdownファイルを管理する。
ファイル不在時はNoneを返し、例外は投げない方針。
"""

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
    """frontmatter付きMDファイルを作成し、ファイルパスを返す。"""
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
    """MDファイルのfrontmatterのみ読み取る。ファイル不在時はNone。"""
    path = Path(md_path).expanduser()
    if not path.exists():
        return None
    post = frontmatter.load(path)
    return dict(post.metadata)


def read_full(md_path: str | Path) -> dict | None:
    """frontmatter + body を読み取る。ファイル不在時はNone。"""
    path = Path(md_path).expanduser()
    if not path.exists():
        return None
    post = frontmatter.load(path)
    return {**dict(post.metadata), "body": post.content}


def exists(md_path: str | Path) -> bool:
    """MDファイルの存在確認。一覧取得時のN+1チェックに使用（軽量）。"""
    return Path(md_path).expanduser().exists()


def delete(md_path: str | Path) -> bool:
    """MDファイルを削除する。補償用（DB登録失敗時にMDを削除）。"""
    path = Path(md_path).expanduser()
    if path.exists():
        path.unlink()
        return True
    return False


def move(md_path: str | Path, dest_dir: Path) -> Path:
    """MDファイルを dest_dir に移動し、新しいパスを返す。"""
    src = Path(md_path).expanduser()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    src.rename(dest)
    return dest
