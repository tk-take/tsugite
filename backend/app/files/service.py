"""ファイル読み取りサービス（パストラバーサル保護付き）。

taskbase配下のファイルのみアクセスを許可し、
ディレクトリトラバーサルによる不正読み取りを防止する。
"""

from pathlib import Path

from fastapi import HTTPException


class FileService:
    """taskbase配下のファイルを安全に読み取るサービス。"""

    def __init__(self, taskbase_dir: Path) -> None:
        self.taskbase_dir = taskbase_dir.resolve()

    def list_directory(self, path: str | None) -> list[dict[str, str]]:
        """指定パスのディレクトリ内容を一覧する。隠しファイルは除外。"""
        if path:
            resolved = (self.taskbase_dir / path).resolve()
            if not resolved.is_relative_to(self.taskbase_dir):
                raise HTTPException(status_code=403, detail="Access denied")
        else:
            resolved = self.taskbase_dir

        if not resolved.exists() or not resolved.is_dir():
            raise HTTPException(status_code=404, detail="Directory not found")

        entries = []
        for child in resolved.iterdir():
            if child.name.startswith("."):
                continue
            # シンボリックリンクがtaskbase外を指す場合は除外
            if not child.resolve().is_relative_to(self.taskbase_dir):
                continue
            entry_type = "directory" if child.is_dir() else "file"
            rel_path = str(child.relative_to(self.taskbase_dir))
            entries.append({"name": child.name, "type": entry_type, "path": rel_path})

        entries.sort(key=lambda e: (e["type"] != "directory", e["name"]))
        return entries

    def read_file(self, path: str) -> dict[str, str]:
        """指定パスのファイルを読み取る。taskbase外へのアクセスは403で拒否。"""
        if not path:
            raise HTTPException(status_code=400, detail="path parameter is required")

        resolved = (self.taskbase_dir / path).resolve()

        # パストラバーサル防止: taskbase外のファイルへのアクセスを拒否
        if not resolved.is_relative_to(self.taskbase_dir):
            raise HTTPException(status_code=403, detail="Access denied")

        if not resolved.exists() or not resolved.is_file():
            raise HTTPException(status_code=404, detail="File not found")

        try:
            content = resolved.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=422, detail="File is not valid UTF-8 text"
            )
        return {"path": path, "content": content}
