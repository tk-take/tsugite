"""FastAPI dependency providers."""

from collections.abc import AsyncIterator

import aiosqlite

from app import config
from app.db.connection import get_db as _get_db
from app.files.service import FileService
from app.tasks.service import TaskService


async def get_db() -> AsyncIterator[aiosqlite.Connection]:
    """Wrap the context-manager get_db for FastAPI Depends."""
    async with _get_db() as db:
        yield db


def get_task_service() -> TaskService:
    return TaskService()


def get_file_service() -> FileService:
    return FileService(taskbase_dir=config.TASKBASE_DIR)
