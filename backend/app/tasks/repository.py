"""tasksテーブルのSQLiteリポジトリ。

タスクのCRUD操作をモジュールレベル関数として提供する。
状態を持たず、db接続は呼び出し元から引数で受け取る。
"""

import json

import aiosqlite


async def insert(
    db: aiosqlite.Connection,
    *,
    id: str,
    title: str,
    md_path: str,
    status: str = "todo",
    priority: str = "medium",
    tags: list[str] | None = None,
    project_id: str | None = None,
) -> dict:
    """新規タスクを挿入し、挿入結果をdictで返す。"""
    tags_json = json.dumps(tags or [])
    await db.execute(
        """
        INSERT INTO tasks (id, title, md_path, status, priority, tags, project_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (id, title, md_path, status, priority, tags_json, project_id),
    )
    await db.commit()
    return await get_by_id(db, id)  # type: ignore[return-value]


async def get_by_id(db: aiosqlite.Connection, id: str) -> dict | None:
    """Get a single task by ID. Returns None if not found."""
    cursor = await db.execute("SELECT * FROM tasks WHERE id = ?", (id,))
    row = await cursor.fetchone()
    if row is None:
        return None
    return _row_to_dict(row)


async def get_all(
    db: aiosqlite.Connection,
    *,
    status: str | None = None,
    exclude_archive: bool = True,
) -> list[dict]:
    """Get all tasks, optionally filtered by status. By default excludes archive."""
    if status:
        cursor = await db.execute(
            "SELECT * FROM tasks WHERE status = ? ORDER BY created_at DESC",
            (status,),
        )
    elif exclude_archive:
        cursor = await db.execute(
            "SELECT * FROM tasks WHERE status != 'archive' ORDER BY created_at DESC"
        )
    else:
        cursor = await db.execute("SELECT * FROM tasks ORDER BY created_at DESC")
    rows = await cursor.fetchall()
    return [_row_to_dict(row) for row in rows]


UPDATABLE_COLUMNS = {"status", "priority", "project_id", "md_path"}


async def update(db: aiosqlite.Connection, id: str, **fields: str) -> dict | None:
    """Update specified fields on a task. Returns updated task or None."""
    if not fields:
        return await get_by_id(db, id)

    invalid = set(fields) - UPDATABLE_COLUMNS
    if invalid:
        raise ValueError(f"Invalid columns: {invalid}")

    set_clauses = [f"{key} = ?" for key in fields]
    set_clauses.append("updated_at = datetime('now')")
    # status が done になる場合は completed_at をセット、done 以外は NULL にクリア
    if "status" in fields:
        if fields["status"] == "done":
            set_clauses.append("completed_at = datetime('now')")
        elif fields["status"] != "archive":
            set_clauses.append("completed_at = NULL")
    values = list(fields.values())
    values.append(id)

    await db.execute(
        f"UPDATE tasks SET {', '.join(set_clauses)} WHERE id = ?",
        values,
    )
    await db.commit()
    return await get_by_id(db, id)


async def get_max_task_number(db: aiosqlite.Connection) -> int:
    """Get the max task number from existing IDs (e.g. task-003 -> 3)."""
    cursor = await db.execute("SELECT MAX(CAST(SUBSTR(id, 6) AS INTEGER)) FROM tasks")
    row = await cursor.fetchone()
    return row[0] or 0


def _row_to_dict(row: aiosqlite.Row) -> dict:
    """Convert an aiosqlite.Row to a dict with parsed tags."""
    d = dict(row)
    d["tags"] = json.loads(d["tags"])
    return d
