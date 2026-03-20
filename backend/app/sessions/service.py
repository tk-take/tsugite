"""Session business logic."""

import logging
from datetime import UTC, datetime
from uuid import uuid4

import aiosqlite

from app.config import TASKBASE_DIR
from app.exceptions import (
    ActiveSessionExists,
    MdFileNotFound,
    SessionNotFound,
    TaskNotDispatchable,
    TmuxCommandFailed,
)
from app.sessions import repository as session_repository
from app.sessions import tmux_gateway
from app.sessions.schemas import SessionResponse, SessionStatus
from app.tasks.schemas import TaskStatus, TaskUpdate
from app.tasks.service import TaskService

logger = logging.getLogger(__name__)

_task_service = TaskService()


async def dispatch(db: aiosqlite.Connection, task_id: str) -> SessionResponse:
    """Dispatch a new session for the given task.

    Creates a tmux session, starts Claude Code, and sends the task MD content
    as the initial prompt.
    """
    # 1. Get task (raises TaskNotFound if missing)
    task = await _task_service.get_task(db, task_id)

    # 2. Check dispatchable status
    if task.status not in (TaskStatus.todo, TaskStatus.in_progress):
        raise TaskNotDispatchable(task_id, task.status.value)

    # 3. Check MD file exists
    if task.md_missing:
        raise MdFileNotFound(task.md_path)

    # 4. Check no active session exists
    active_session = await session_repository.get_active_by_task(db, task_id)
    if active_session is not None:
        raise ActiveSessionExists(task_id, active_session["tmux_name"])

    # 5. Check tmux availability
    if not await tmux_gateway.is_available():
        raise TmuxCommandFailed("tmux is not available")

    # 6. Determine session number
    session_num = await session_repository.count_by_task(db, task_id)

    # 7. Build tmux name
    tmux_name = f"{task_id}-{session_num + 1}"

    # 8. Generate session ID
    session_id = str(uuid4())

    # 9. Insert session record
    await session_repository.insert(db, session_id, task_id, tmux_name, "running")

    # 10. Start tmux session
    try:
        await tmux_gateway.new_session(
            tmux_name,
            env={"TASK_ID": task_id, "SESSION_ID": session_id},
            working_dir=TASKBASE_DIR,
        )
    except Exception:
        # 11. Compensate on tmux failure
        await session_repository.update_status(db, session_id, "finished")
        raise

    # 12. Wait for Claude Code to become ready (polls capture-pane for prompt)
    await tmux_gateway.wait_for_ready(tmux_name)

    # 13. Send MD content as initial prompt
    await tmux_gateway.send_text_via_buffer(tmux_name, task.body)

    # 14. Update task status if needed
    if task.status == TaskStatus.todo:
        await _task_service.update_task(
            db, task_id, TaskUpdate(status=TaskStatus.in_progress)
        )

    # 15. Return session response
    session = await session_repository.get_by_id(db, session_id)
    return SessionResponse(**session, tmux_alive=True)  # type: ignore[arg-type]


async def finish_session(db: aiosqlite.Connection, session_id: str) -> SessionResponse:
    """Manually finish a session.

    Kills the tmux session if alive, updates DB status to finished.
    If already finished, returns as-is. Does not change tasks.status.
    """
    session = await session_repository.get_by_id(db, session_id)
    if session is None:
        raise SessionNotFound(session_id)

    # Already finished — return as-is
    if session["status"] == SessionStatus.finished.value:
        return SessionResponse(**session, tmux_alive=False)

    # Kill tmux session if alive (ignore errors if already gone)
    try:
        if await tmux_gateway.has_session(session["tmux_name"]):
            await tmux_gateway.kill_session(session["tmux_name"])
    except Exception:
        logger.warning(
            "Failed to kill tmux session %s, proceeding with DB update",
            session["tmux_name"],
        )

    # Update DB status to finished
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
    updated = await session_repository.update_status(
        db, session_id, "finished", ended_at=now
    )
    return SessionResponse(**updated, tmux_alive=False)  # type: ignore[arg-type]


async def get_session(db: aiosqlite.Connection, session_id: str) -> SessionResponse:
    """Get a session by ID with tmux alive check."""
    session = await session_repository.get_by_id(db, session_id)
    if session is None:
        raise SessionNotFound(session_id)
    return await _check_tmux_alive(db, session)


async def list_sessions(
    db: aiosqlite.Connection, status: str | None = None
) -> list[SessionResponse]:
    """List all sessions with tmux alive checks."""
    sessions = await session_repository.get_all(db, status=status)
    return [await _check_tmux_alive(db, s) for s in sessions]


async def list_sessions_by_task(
    db: aiosqlite.Connection, task_id: str
) -> list[SessionResponse]:
    """List all sessions for a task with tmux alive checks."""
    # Verify task exists (raises TaskNotFound if not)
    await _task_service.get_task(db, task_id)
    sessions = await session_repository.get_by_task_id(db, task_id)
    return [await _check_tmux_alive(db, s) for s in sessions]


async def _check_tmux_alive(db: aiosqlite.Connection, session: dict) -> SessionResponse:
    """Check if the tmux session is alive and repair if lost.

    For finished sessions, tmux_alive is always False without checking.
    For running/suspended sessions, checks tmux and repairs if lost.
    """
    if session["status"] in (
        SessionStatus.running.value,
        SessionStatus.suspended.value,
        SessionStatus.stopped.value,
    ):
        alive = await tmux_gateway.has_session(session["tmux_name"])
        if not alive:
            await _repair_lost_session(db, session)
            # Re-read session after repair
            session = await session_repository.get_by_id(db, session["id"])  # type: ignore[assignment]
            return SessionResponse(**session, tmux_alive=False)  # type: ignore[arg-type]
        return SessionResponse(**session, tmux_alive=True)

    # finished sessions
    return SessionResponse(**session, tmux_alive=False)


async def _repair_lost_session(db: aiosqlite.Connection, session: dict) -> None:
    """Repair a session whose tmux session has been lost.

    Updates sessions.status to finished but does NOT change tasks.status.
    """
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
    await session_repository.update_status(db, session["id"], "finished", ended_at=now)
    logger.warning(
        "tmux session lost: %s, auto-repaired session %s to finished",
        session["tmux_name"],
        session["id"],
    )
