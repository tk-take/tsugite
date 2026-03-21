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

        content = resolved.read_text(encoding="utf-8")
        return {"path": path, "content": content}
