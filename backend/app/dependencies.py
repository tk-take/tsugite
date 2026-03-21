"""FastAPI Dependsで注入するサービス・DB接続のファクトリ。

Router層から Depends() 経由で呼び出され、
DB接続やServiceインスタンスを提供する。
"""

from collections.abc import AsyncIterator

import aiosqlite

from app import config
from app.db.connection import get_db as _get_db
from app.files.service import FileService
from app.tasks.service import TaskService


async def get_db() -> AsyncIterator[aiosqlite.Connection]:
    """connection.pyのコンテキストマネージャをFastAPI Depends用にラップする。"""
    async with _get_db() as db:
        yield db


def get_task_service() -> TaskService:
    """TaskServiceインスタンスを生成して返す。"""
    return TaskService()


def get_file_service() -> FileService:
    """FileServiceインスタンスを生成して返す。"""
    return FileService(taskbase_dir=config.TASKBASE_DIR)
