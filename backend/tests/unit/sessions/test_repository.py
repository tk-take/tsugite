"""Tests for sessions.repository."""

import aiosqlite

from app.db.connection import init_db
from app.sessions import repository


async def _insert_task(db: aiosqlite.Connection, task_id: str = "task-001") -> None:
    """Insert a dummy task for FK constraint."""
    await db.execute(
        "INSERT INTO tasks (id, title, md_path) VALUES (?, ?, ?)",
        (task_id, f"Task {task_id}", f"/tmp/{task_id}.md"),
    )
    await db.commit()


async def test_insert_and_get_by_id(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await _insert_task(db)

        row = await repository.insert(
            db, "sess-001", "task-001", "task-001-1", "running"
        )
        assert row["id"] == "sess-001"
        assert row["task_id"] == "task-001"
        assert row["tmux_name"] == "task-001-1"
        assert row["status"] == "running"
        assert row["started_at"] is not None
        assert row["ended_at"] is None


async def test_get_by_id_not_found(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        assert await repository.get_by_id(db, "nonexistent") is None


async def test_get_all(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await _insert_task(db)

        await repository.insert(db, "sess-001", "task-001", "task-001-1", "running")
        await repository.insert(db, "sess-002", "task-001", "task-001-2", "finished")

        all_sessions = await repository.get_all(db)
        assert len(all_sessions) == 2

        running_only = await repository.get_all(db, status="running")
        assert len(running_only) == 1
        assert running_only[0]["id"] == "sess-001"

        finished_only = await repository.get_all(db, status="finished")
        assert len(finished_only) == 1
        assert finished_only[0]["id"] == "sess-002"


async def test_get_by_task_id(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await _insert_task(db, "task-001")
        await _insert_task(db, "task-002")

        # Insert with explicit started_at to control ordering
        await db.execute(
            "INSERT INTO sessions"
            " (id, task_id, tmux_name, status, started_at)"
            " VALUES (?, ?, ?, ?, ?)",
            ("sess-001", "task-001", "task-001-1", "running", "2026-03-15T10:00:00"),
        )
        await db.execute(
            "INSERT INTO sessions"
            " (id, task_id, tmux_name, status, started_at)"
            " VALUES (?, ?, ?, ?, ?)",
            ("sess-002", "task-001", "task-001-2", "finished", "2026-03-15T11:00:00"),
        )
        await db.execute(
            "INSERT INTO sessions"
            " (id, task_id, tmux_name, status, started_at)"
            " VALUES (?, ?, ?, ?, ?)",
            ("sess-003", "task-002", "task-002-1", "running", "2026-03-15T10:00:00"),
        )
        await db.commit()

        task1_sessions = await repository.get_by_task_id(db, "task-001")
        assert len(task1_sessions) == 2
        # Should be ordered by started_at DESC
        assert task1_sessions[0]["id"] == "sess-002"
        assert task1_sessions[1]["id"] == "sess-001"

        task2_sessions = await repository.get_by_task_id(db, "task-002")
        assert len(task2_sessions) == 1
        assert task2_sessions[0]["id"] == "sess-003"

        empty = await repository.get_by_task_id(db, "task-999")
        assert empty == []


async def test_get_active_by_task(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await _insert_task(db)

        # No sessions yet
        assert await repository.get_active_by_task(db, "task-001") is None

        # Add a finished session — should not count as active
        await db.execute(
            "INSERT INTO sessions"
            " (id, task_id, tmux_name, status, started_at)"
            " VALUES (?, ?, ?, ?, ?)",
            ("sess-001", "task-001", "task-001-1", "finished", "2026-03-15T09:00:00"),
        )
        await db.commit()
        assert await repository.get_active_by_task(db, "task-001") is None

        # Add a running session — should be active
        await db.execute(
            "INSERT INTO sessions"
            " (id, task_id, tmux_name, status, started_at)"
            " VALUES (?, ?, ?, ?, ?)",
            ("sess-002", "task-001", "task-001-2", "running", "2026-03-15T10:00:00"),
        )
        await db.commit()
        active = await repository.get_active_by_task(db, "task-001")
        assert active is not None
        assert active["id"] == "sess-002"
        assert active["status"] == "running"

        # Add a suspended session (most recent) — should return suspended
        await db.execute(
            "INSERT INTO sessions"
            " (id, task_id, tmux_name, status, started_at)"
            " VALUES (?, ?, ?, ?, ?)",
            ("sess-003", "task-001", "task-001-3", "suspended", "2026-03-15T11:00:00"),
        )
        await db.commit()
        active = await repository.get_active_by_task(db, "task-001")
        assert active is not None
        assert active["id"] == "sess-003"
        assert active["status"] == "suspended"


async def test_count_by_task(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await _insert_task(db)

        assert await repository.count_by_task(db, "task-001") == 0

        await repository.insert(db, "sess-001", "task-001", "task-001-1", "running")
        assert await repository.count_by_task(db, "task-001") == 1

        await repository.insert(db, "sess-002", "task-001", "task-001-2", "finished")
        assert await repository.count_by_task(db, "task-001") == 2

        # Different task should not count
        assert await repository.count_by_task(db, "task-002") == 0


async def test_insert_with_claude_session_id(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await _insert_task(db)

        row = await repository.insert(
            db,
            "sess-001",
            "task-001",
            "task-001-1",
            "running",
            claude_session_id="claude-uuid-123",
        )
        assert row["claude_session_id"] == "claude-uuid-123"


async def test_update_claude_session_id(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await _insert_task(db)

        await repository.insert(db, "sess-001", "task-001", "task-001-1", "running")

        # Initially NULL
        row = await repository.get_by_id(db, "sess-001")
        assert row["claude_session_id"] is None

        # Update
        updated = await repository.update_claude_session_id(
            db, "sess-001", "claude-uuid-456"
        )
        assert updated is not None
        assert updated["claude_session_id"] == "claude-uuid-456"

        # Verify via get_by_id
        row = await repository.get_by_id(db, "sess-001")
        assert row["claude_session_id"] == "claude-uuid-456"


async def test_update_claude_session_id_not_found(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        result = await repository.update_claude_session_id(
            db, "nonexistent", "claude-uuid"
        )
        assert result is None


async def test_update_status(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await _insert_task(db)
        await repository.insert(db, "sess-001", "task-001", "task-001-1", "running")

        # Update status only
        updated = await repository.update_status(db, "sess-001", "suspended")
        assert updated is not None
        assert updated["status"] == "suspended"
        assert updated["ended_at"] is None

        # Update status with ended_at
        updated = await repository.update_status(
            db, "sess-001", "finished", ended_at="2026-03-15T12:00:00"
        )
        assert updated is not None
        assert updated["status"] == "finished"
        assert updated["ended_at"] == "2026-03-15T12:00:00"


async def test_update_status_not_found(tmp_path):
    db_path = tmp_path / "test.sqlite"
    await init_db(db_path=db_path)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        result = await repository.update_status(db, "nonexistent", "finished")
        assert result is None
