"""Tests for tasks.repository."""

import aiosqlite

from app.db.connection import init_db
from app.tasks import repository


async def test_insert_and_get_by_id(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        row = await repository.insert(
            db, id="task-001", title="Test Task", md_path="/tmp/task-001.md"
        )
        assert row["id"] == "task-001"
        assert row["title"] == "Test Task"
        assert row["status"] == "todo"
        assert row["priority"] == "medium"
        assert row["tags"] == []

        fetched = await repository.get_by_id(db, "task-001")
        assert fetched is not None
        assert fetched["id"] == "task-001"


async def test_get_by_id_not_found(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        assert await repository.get_by_id(db, "task-999") is None


async def test_get_all_and_filter(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await repository.insert(
            db, id="task-001", title="A", md_path="/tmp/a.md", status="todo"
        )
        await repository.insert(
            db, id="task-002", title="B", md_path="/tmp/b.md", status="done"
        )

        all_tasks = await repository.get_all(db)
        assert len(all_tasks) == 2

        todo_only = await repository.get_all(db, status="todo")
        assert len(todo_only) == 1
        assert todo_only[0]["id"] == "task-001"


async def test_update(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await repository.insert(db, id="task-001", title="T", md_path="/tmp/t.md")
        updated = await repository.update(db, "task-001", status="done")
        assert updated is not None
        assert updated["status"] == "done"

        not_found = await repository.update(db, "task-999", status="done")
        assert not_found is None


async def test_get_max_task_number(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        assert await repository.get_max_task_number(db) == 0

        await repository.insert(db, id="task-005", title="T", md_path="/tmp/t.md")
        assert await repository.get_max_task_number(db) == 5


async def test_insert_with_tags(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        row = await repository.insert(
            db,
            id="task-001",
            title="Tagged",
            md_path="/tmp/t.md",
            tags=["backend", "api"],
        )
        assert row["tags"] == ["backend", "api"]
