"""File reading service with path traversal protection."""

from pathlib import Path

from fastapi import HTTPException


class FileService:
    def __init__(self, taskbase_dir: Path) -> None:
        self.taskbase_dir = taskbase_dir.resolve()

    def read_file(self, path: str) -> dict[str, str]:
        if not path:
            raise HTTPException(status_code=400, detail="path parameter is required")

        resolved = (self.taskbase_dir / path).resolve()

        if not resolved.is_relative_to(self.taskbase_dir):
            raise HTTPException(status_code=403, detail="Access denied")

        if not resolved.exists() or not resolved.is_file():
            raise HTTPException(status_code=404, detail="File not found")

        content = resolved.read_text(encoding="utf-8")
        return {"path": path, "content": content}
