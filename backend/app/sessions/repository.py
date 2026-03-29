"""sessionsテーブルのSQLiteリポジトリ。

セッションのCRUD操作をモジュールレベル関数として提供する。
状態を持たず、db接続は呼び出し元から引数で受け取る。
"""

import aiosqlite


async def insert(
    db: aiosqlite.Connection,
    id: str,
    task_id: str | None,
    tmux_name: str,
    status: str,
    claude_session_id: str | None = None,
    session_type: str = "task",
) -> dict:
    """新規セッションを挿入し、挿入結果をdictで返す。"""
    await db.execute(
        """
        INSERT INTO sessions
            (id, task_id, tmux_name, status, status_changed_at,
             claude_session_id, session_type)
        VALUES (?, ?, ?, ?, datetime('now'), ?, ?)
        """,
        (id, task_id, tmux_name, status, claude_session_id, session_type),
    )
    await db.commit()
    return await get_by_id(db, id)  # type: ignore[return-value]


async def get_by_id(db: aiosqlite.Connection, id: str) -> dict | None:
    """IDでセッションを1件取得する。存在しなければNone。"""
    cursor = await db.execute("SELECT * FROM sessions WHERE id = ?", (id,))
    row = await cursor.fetchone()
    if row is None:
        return None
    return dict(row)


async def get_all(db: aiosqlite.Connection, status: str | None = None) -> list[dict]:
    """全セッションを取得する。statusで任意フィルタ可能。"""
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
    """タスクに紐づく全セッションを取得する（started_at降順）。"""
    cursor = await db.execute(
        "SELECT * FROM sessions WHERE task_id = ? ORDER BY started_at DESC",
        (task_id,),
    )
    rows = await cursor.fetchall()
    return [dict(row) for row in rows]


async def get_active_by_task(db: aiosqlite.Connection, task_id: str) -> dict | None:
    """タスクのアクティブなセッション（running/suspended/stopped）を取得する。"""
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
    """タスクの全セッション数を返す。tmux_nameの通番決定に使用。"""
    cursor = await db.execute(
        "SELECT COUNT(*) FROM sessions WHERE task_id = ?",
        (task_id,),
    )
    row = await cursor.fetchone()
    return row[0]


async def update_claude_session_id(
    db: aiosqlite.Connection, id: str, claude_session_id: str
) -> dict | None:
    """セッションのclaude_session_idを更新する。resume機能用。"""
    await db.execute(
        "UPDATE sessions SET claude_session_id = ? WHERE id = ?",
        (claude_session_id, id),
    )
    await db.commit()
    return await get_by_id(db, id)


async def reactivate(db: aiosqlite.Connection, id: str) -> dict | None:
    """終了済みセッションを再有効化する（statusをrunningに、ended_atをクリア）。"""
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
    """アクティブなタスク作成セッション（session_type='create_task'）を取得する。"""
    cursor = await db.execute(
        """
        SELECT * FROM sessions
        WHERE session_type = 'create_task' AND status IN ('running', 'suspended', 'stopped')
        ORDER BY started_at DESC LIMIT 1
        """
    )
    row = await cursor.fetchone()
    if row is None:
        return None
    return dict(row)


async def max_task_creation_number(db: aiosqlite.Connection) -> int:
    """task-create-N形式のtmux名で使われている最大番号を取得する。"""
    cursor = await db.execute(
        "SELECT MAX(CAST(SUBSTR(tmux_name, 13) AS INTEGER)) "
        "FROM sessions WHERE tmux_name LIKE 'task-create-%'"
    )
    row = await cursor.fetchone()
    return row[0] or 0


async def get_free_sessions(db: aiosqlite.Connection) -> list[dict]:
    """フリーセッション一覧を取得する（started_at DESC）。"""
    cursor = await db.execute(
        "SELECT * FROM sessions WHERE session_type = 'free' ORDER BY started_at DESC"
    )
    rows = await cursor.fetchall()
    return [dict(row) for row in rows]


async def get_active_free_session(db: aiosqlite.Connection) -> dict | None:
    """アクティブなフリーセッションを取得する。"""
    cursor = await db.execute(
        """
        SELECT * FROM sessions
        WHERE session_type = 'free'
          AND status IN ('running', 'suspended', 'stopped')
        ORDER BY started_at DESC LIMIT 1
        """
    )
    row = await cursor.fetchone()
    if row is None:
        return None
    return dict(row)


async def max_free_session_number(db: aiosqlite.Connection) -> int:
    """free-N形式のtmux名で使われている最大番号を取得する。"""
    cursor = await db.execute(
        "SELECT MAX(CAST(SUBSTR(tmux_name, 6) AS INTEGER)) "
        "FROM sessions WHERE tmux_name LIKE 'free-%'"
    )
    row = await cursor.fetchone()
    return row[0] or 0


async def update_task_id(
    db: aiosqlite.Connection, id: str, task_id: str
) -> dict | None:
    """セッションのtask_idを更新する（NULL → 作成されたタスクID）。"""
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
    """セッションのstatusを更新する。ended_atも任意で設定可能。"""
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
