"""SQLite repository for the sessions table."""

import aiosqlite


async def insert(
    db: aiosqlite.Connection,
    id: str,
    task_id: str | None,
    tmux_name: str,
    status: str,
    claude_session_id: str | None = None,
) -> dict:
    """Insert a new session and return it as a dict."""
    await db.execute(
        """
        INSERT INTO sessions
            (id, task_id, tmux_name, status, status_changed_at, claude_session_id)
        VALUES (?, ?, ?, ?, datetime('now'), ?)
        """,
        (id, task_id, tmux_name, status, claude_session_id),
    )
    await db.commit()
    return await get_by_id(db, id)  # type: ignore[return-value]


async def get_by_id(db: aiosqlite.Connection, id: str) -> dict | None:
    """Get a single session by ID. Returns None if not found."""
    cursor = await db.execute("SELECT * FROM sessions WHERE id = ?", (id,))
    row = await cursor.fetchone()
    if row is None:
        return None
    return dict(row)


async def get_all(db: aiosqlite.Connection, status: str | None = None) -> list[dict]:
    """Get all sessions, optionally filtered by status."""
    if status:
        cursor = await db.execute(
            "SELECT * FROM sessions WHERE status = ? ORDER BY started_at DESC",
            (status,),
        )
    else:
        cursor = await db.execute("SELECT * FROM sessions ORDER BY started_at DESC")
    rows = await cursor.fetchall()
    return [dict(row) for row in rows]


async def get_by_task_id(db: aiosqlite.Connection, task_id: str) -> list[dict]:
    """Get all sessions for a task, ordered by started_at DESC."""
    cursor = await db.execute(
        "SELECT * FROM sessions WHERE task_id = ? ORDER BY started_at DESC",
        (task_id,),
    )
    rows = await cursor.fetchall()
    return [dict(row) for row in rows]


async def get_active_by_task(db: aiosqlite.Connection, task_id: str) -> dict | None:
    """Get the most recent running/suspended/stopped session for a task."""
    cursor = await db.execute(
        """
        SELECT * FROM sessions
        WHERE task_id = ? AND status IN ('running', 'suspended', 'stopped')
        ORDER BY started_at DESC LIMIT 1
        """,
        (task_id,),
    )
    row = await cursor.fetchone()
    if row is None:
        return None
    return dict(row)


async def count_by_task(db: aiosqlite.Connection, task_id: str) -> int:
    """Count total sessions for a task."""
    cursor = await db.execute(
        "SELECT COUNT(*) FROM sessions WHERE task_id = ?",
        (task_id,),
    )
    row = await cursor.fetchone()
    return row[0]


async def update_claude_session_id(
    db: aiosqlite.Connection, id: str, claude_session_id: str
) -> dict | None:
    """Update the claude_session_id for a session."""
    await db.execute(
        "UPDATE sessions SET claude_session_id = ? WHERE id = ?",
        (claude_session_id, id),
    )
    await db.commit()
    return await get_by_id(db, id)


async def reactivate(db: aiosqlite.Connection, id: str) -> dict | None:
    """Reactivate a finished session: set status to running, clear ended_at."""
    await db.execute(
        "UPDATE sessions SET status = 'running', ended_at = NULL,"
        " status_changed_at = datetime('now') WHERE id = ?",
        (id,),
    )
    await db.commit()
    return await get_by_id(db, id)


async def get_active_task_creation_session(
    db: aiosqlite.Connection,
) -> dict | None:
    """Get the most recent running task creation session (task_id IS NULL)."""
    cursor = await db.execute(
        """
        SELECT * FROM sessions
        WHERE task_id IS NULL AND status IN ('running', 'suspended', 'stopped')
        ORDER BY started_at DESC LIMIT 1
        """
    )
    row = await cursor.fetchone()
    if row is None:
        return None
    return dict(row)


async def max_task_creation_number(db: aiosqlite.Connection) -> int:
    """Get the max number used in task-create-N tmux names."""
    cursor = await db.execute(
        "SELECT MAX(CAST(SUBSTR(tmux_name, 13) AS INTEGER)) "
        "FROM sessions WHERE tmux_name LIKE 'task-create-%'"
    )
    row = await cursor.fetchone()
    return row[0] or 0


async def update_task_id(
    db: aiosqlite.Connection, id: str, task_id: str
) -> dict | None:
    """Update the task_id for a session (NULL -> created task ID)."""
    await db.execute(
        "UPDATE sessions SET task_id = ? WHERE id = ?",
        (task_id, id),
    )
    await db.commit()
    return await get_by_id(db, id)


async def update_status(
    db: aiosqlite.Connection,
    id: str,
    status: str,
    ended_at: str | None = None,
) -> dict | None:
    """Update session status and optionally ended_at.

    Returns updated session or None.
    """
    if ended_at is not None:
        await db.execute(
            "UPDATE sessions SET status = ?, ended_at = ?,"
            " status_changed_at = datetime('now') WHERE id = ?",
            (status, ended_at, id),
        )
    else:
        await db.execute(
            "UPDATE sessions SET status = ?,"
            " status_changed_at = datetime('now') WHERE id = ?",
            (status, id),
        )
    await db.commit()
    return await get_by_id(db, id)
