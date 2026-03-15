"""Tests for tasks.service."""

import aiosqlite
import pytest

from app.db.connection import init_db
from app.exceptions import TaskNotFound
from app.tasks.schemas import TaskCreate, TaskStatus, TaskUpdate
from app.tasks.service import TaskService


async def _setup(tmp_path, monkeypatch):
    """Set up DB and TASKS_DIR, return (db_path, service)."""
    db_path = tmp_path / "test.sqlite"
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    await init_db(db_path=db_path)

    # Override TASKS_DIR via monkeypatch so it auto-restores after test
    import app.config

    monkeypatch.setattr(app.config, "TASKS_DIR", tasks_dir)

    return db_path, TaskService()


async def test_create_task(tmp_path, monkeypatch):
    db_path, service = await _setup(tmp_path, monkeypatch)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        result = await service.create_task(
            db, TaskCreate(title="My Task", body="Details", tags=["test"])
        )
        assert result.id == "task-001"
        assert result.title == "My Task"
        assert result.body == "Details"
        assert result.status == TaskStatus.todo
        assert result.tags == ["test"]


async def test_create_task_auto_increment(tmp_path, monkeypatch):
    db_path, service = await _setup(tmp_path, monkeypatch)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        t1 = await service.create_task(db, TaskCreate(title="First"))
        t2 = await service.create_task(db, TaskCreate(title="Second"))
        assert t1.id == "task-001"
        assert t2.id == "task-002"


async def test_get_task(tmp_path, monkeypatch):
    db_path, service = await _setup(tmp_path, monkeypatch)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        created = await service.create_task(db, TaskCreate(title="T", body="Body text"))
        detail = await service.get_task(db, created.id)
        assert detail.id == created.id
        assert "Body text" in detail.body
        assert detail.md_missing is False


async def test_get_task_not_found(tmp_path, monkeypatch):
    db_path, service = await _setup(tmp_path, monkeypatch)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        with pytest.raises(TaskNotFound):
            await service.get_task(db, "task-999")


async def test_get_task_md_missing(tmp_path, monkeypatch):
    db_path, service = await _setup(tmp_path, monkeypatch)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        created = await service.create_task(db, TaskCreate(title="T"))
        # Delete the MD file
        from pathlib import Path

        Path(created.md_path).unlink()

        detail = await service.get_task(db, created.id)
        assert detail.md_missing is True


async def test_list_tasks(tmp_path, monkeypatch):
    db_path, service = await _setup(tmp_path, monkeypatch)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await service.create_task(db, TaskCreate(title="A"))
        await service.create_task(db, TaskCreate(title="B"))

        all_tasks = await service.list_tasks(db)
        assert len(all_tasks) == 2

        todo_tasks = await service.list_tasks(db, status=TaskStatus.todo)
        assert len(todo_tasks) == 2

        done_tasks = await service.list_tasks(db, status=TaskStatus.done)
        assert len(done_tasks) == 0


async def test_update_task(tmp_path, monkeypatch):
    db_path, service = await _setup(tmp_path, monkeypatch)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        created = await service.create_task(db, TaskCreate(title="T"))

        updated = await service.update_task(
            db, created.id, TaskUpdate(status=TaskStatus.done)
        )
        assert updated.status == TaskStatus.done


async def test_update_task_not_found(tmp_path, monkeypatch):
    db_path, service = await _setup(tmp_path, monkeypatch)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        with pytest.raises(TaskNotFound):
            await service.update_task(
                db, "task-999", TaskUpdate(status=TaskStatus.done)
            )
