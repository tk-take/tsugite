"""Tests for sessions.service."""

from unittest.mock import AsyncMock, patch

import pytest

from app.exceptions import (
    ActiveSessionExists,
    MdFileNotFound,
    SessionNotFound,
    SessionNotResumable,
    TaskNotDispatchable,
    TaskNotFound,
    TmuxCommandFailed,
)
from app.sessions import service
from app.sessions.schemas import SessionStatus
from app.tasks.schemas import TaskDetail, TaskPriority, TaskStatus, TaskUpdate


def _make_task(
    task_id: str = "task-001",
    status: TaskStatus = TaskStatus.todo,
    md_missing: bool = False,
    body: str = "# Task\nDo something.",
) -> TaskDetail:
    """Create a TaskDetail for testing."""
    return TaskDetail(
        id=task_id,
        title="Test Task",
        status=status,
        priority=TaskPriority.medium,
        tags=[],
        created_at="2026-03-15T10:00:00",
        updated_at="2026-03-15T10:00:00",
        md_path=f"/tmp/{task_id}.md",
        md_missing=md_missing,
        body=body,
    )


def _make_session_row(
    session_id: str = "sess-001",
    task_id: str = "task-001",
    tmux_name: str = "task-001-1",
    status: str = "running",
    started_at: str = "2026-03-15T10:00:00",
    ended_at: str | None = None,
    claude_session_id: str | None = None,
    session_type: str = "task",
) -> dict:
    return {
        "id": session_id,
        "task_id": task_id,
        "tmux_name": tmux_name,
        "status": status,
        "started_at": started_at,
        "ended_at": ended_at,
        "claude_session_id": claude_session_id,
        "session_type": session_type,
    }


@pytest.fixture
def mock_db():
    return AsyncMock()


@pytest.fixture
def mock_task_service():
    with patch.object(service, "_task_service") as m:
        yield m


@pytest.fixture
def mock_tmux():
    with patch.object(service, "tmux_gateway") as m:
        yield m


@pytest.fixture
def mock_repo():
    with patch.object(service, "session_repository") as m:
        yield m


class TestDispatch:
    """Tests for service.dispatch."""

    async def test_dispatch_normal_todo(
        self,
        mock_db,
        mock_task_service,
        mock_tmux,
        mock_repo,
    ):
        """Normal dispatch flow: todo task -> creates session,
        starts tmux, updates to in_progress."""
        task = _make_task(status=TaskStatus.todo)
        mock_task_service.get_task = AsyncMock(return_value=task)
        mock_task_service.update_task = AsyncMock()
        mock_repo.get_active_by_task = AsyncMock(return_value=None)
        mock_tmux.is_available = AsyncMock(return_value=True)
        mock_repo.count_by_task = AsyncMock(return_value=2)
        mock_repo.insert = AsyncMock(return_value=_make_session_row())
        mock_tmux.new_session = AsyncMock()
        mock_tmux.wait_for_ready = AsyncMock()
        mock_tmux.send_text_via_buffer = AsyncMock()
        mock_repo.get_by_id = AsyncMock(
            return_value=_make_session_row(tmux_name="task-001-3")
        )

        result = await service.dispatch(mock_db, "task-001")

        assert result.status == SessionStatus.running
        assert result.tmux_alive is True
        assert result.tmux_name == "task-001-3"

        # Verify tmux session created with --session-id
        mock_tmux.new_session.assert_called_once()
        call_args = mock_tmux.new_session.call_args
        assert call_args[0][0] == "task-001-3"
        assert call_args[1]["working_dir"] is not None
        assert call_args[1]["claude_session_id"] is not None

        # Verify wait_for_ready called
        mock_tmux.wait_for_ready.assert_called_once_with("task-001-3")

        # Verify MD content sent
        mock_tmux.send_text_via_buffer.assert_called_once_with(
            "task-001-3", "# Task\nDo something."
        )

        # Verify task status updated to in_progress
        mock_task_service.update_task.assert_called_once()
        update_call = mock_task_service.update_task.call_args
        assert update_call[0][1] == "task-001"
        update_arg = update_call[0][2]
        assert isinstance(update_arg, TaskUpdate)
        assert update_arg.status == TaskStatus.in_progress

        # Verify claude_session_id is stored in insert call
        insert_call = mock_repo.insert.call_args
        assert insert_call[1]["claude_session_id"] is not None

    async def test_dispatch_in_progress_no_status_change(
        self,
        mock_db,
        mock_task_service,
        mock_tmux,
        mock_repo,
    ):
        """Dispatching an in_progress task should NOT update task status."""
        task = _make_task(status=TaskStatus.in_progress)
        mock_task_service.get_task = AsyncMock(return_value=task)
        mock_repo.get_active_by_task = AsyncMock(return_value=None)
        mock_tmux.is_available = AsyncMock(return_value=True)
        mock_repo.count_by_task = AsyncMock(return_value=0)
        mock_repo.insert = AsyncMock(return_value=_make_session_row())
        mock_tmux.new_session = AsyncMock()
        mock_tmux.wait_for_ready = AsyncMock()
        mock_tmux.send_text_via_buffer = AsyncMock()
        mock_repo.get_by_id = AsyncMock(
            return_value=_make_session_row(tmux_name="task-001-1")
        )

        result = await service.dispatch(mock_db, "task-001")

        assert result.status == SessionStatus.running
        # Should NOT update task status
        mock_task_service.update_task.assert_not_called()

    async def test_dispatch_active_session_exists(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Should raise ActiveSessionExists when running/suspended session exists."""
        task = _make_task(status=TaskStatus.todo)
        mock_task_service.get_task = AsyncMock(return_value=task)
        mock_repo.get_active_by_task = AsyncMock(
            return_value=_make_session_row(tmux_name="task-001-2", status="running")
        )

        with pytest.raises(ActiveSessionExists) as exc_info:
            await service.dispatch(mock_db, "task-001")

        assert "task-001-2" in str(exc_info.value)

    async def test_dispatch_md_missing(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Should raise MdFileNotFound when MD file is missing."""
        task = _make_task(md_missing=True)
        mock_task_service.get_task = AsyncMock(return_value=task)

        with pytest.raises(MdFileNotFound):
            await service.dispatch(mock_db, "task-001")

    async def test_dispatch_not_dispatchable(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Should raise TaskNotDispatchable for done/archive/backlog tasks."""
        task = _make_task(status=TaskStatus.done)
        mock_task_service.get_task = AsyncMock(return_value=task)

        with pytest.raises(TaskNotDispatchable):
            await service.dispatch(mock_db, "task-001")

    async def test_dispatch_tmux_not_available(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Should raise TmuxCommandFailed when tmux is not available."""
        task = _make_task(status=TaskStatus.todo)
        mock_task_service.get_task = AsyncMock(return_value=task)
        mock_repo.get_active_by_task = AsyncMock(return_value=None)
        mock_tmux.is_available = AsyncMock(return_value=False)

        with pytest.raises(TmuxCommandFailed):
            await service.dispatch(mock_db, "task-001")

    async def test_dispatch_tmux_start_failure_compensates(
        self,
        mock_db,
        mock_task_service,
        mock_tmux,
        mock_repo,
    ):
        """When tmux new_session fails, session should be
        marked as finished (compensation)."""
        task = _make_task(status=TaskStatus.todo)
        mock_task_service.get_task = AsyncMock(return_value=task)
        mock_repo.get_active_by_task = AsyncMock(return_value=None)
        mock_tmux.is_available = AsyncMock(return_value=True)
        mock_repo.count_by_task = AsyncMock(return_value=0)
        mock_repo.insert = AsyncMock(return_value=_make_session_row())
        mock_tmux.new_session = AsyncMock(
            side_effect=TmuxCommandFailed("tmux new-session failed")
        )
        mock_repo.update_status = AsyncMock()

        with pytest.raises(TmuxCommandFailed):
            await service.dispatch(mock_db, "task-001")

        # Verify compensation: session marked as finished
        mock_repo.update_status.assert_called_once()
        call_args = mock_repo.update_status.call_args
        assert call_args[0][2] == "finished"


class TestCheckTmuxAlive:
    """Tests for _check_tmux_alive and _repair_lost_session."""

    async def test_running_session_alive(self, mock_db, mock_tmux, mock_repo):
        """Running session with tmux alive -> tmux_alive=True."""
        session = _make_session_row(status="running")
        mock_tmux.has_session = AsyncMock(return_value=True)

        result = await service._check_tmux_alive(mock_db, session)

        assert result.tmux_alive is True
        assert result.status == SessionStatus.running

    async def test_running_session_lost_auto_repair(
        self, mock_db, mock_tmux, mock_repo
    ):
        """Running session with tmux lost -> auto-repair
        to finished, tmux_alive=False."""
        session = _make_session_row(status="running")
        mock_tmux.has_session = AsyncMock(return_value=False)
        mock_repo.update_status = AsyncMock()
        mock_repo.get_by_id = AsyncMock(
            return_value=_make_session_row(status="finished")
        )

        result = await service._check_tmux_alive(mock_db, session)

        assert result.tmux_alive is False
        assert result.status == SessionStatus.finished

        # Verify only session status updated, not task status
        mock_repo.update_status.assert_called_once()
        call_args = mock_repo.update_status.call_args
        assert call_args[0][2] == "finished"
        assert call_args[1]["ended_at"] is not None

    async def test_suspended_session_lost_auto_repair(
        self, mock_db, mock_tmux, mock_repo
    ):
        """Suspended session with tmux lost -> auto-repair to finished."""
        session = _make_session_row(status="suspended")
        mock_tmux.has_session = AsyncMock(return_value=False)
        mock_repo.update_status = AsyncMock()
        mock_repo.get_by_id = AsyncMock(
            return_value=_make_session_row(status="finished")
        )

        result = await service._check_tmux_alive(mock_db, session)

        assert result.tmux_alive is False
        assert result.status == SessionStatus.finished

    async def test_stopped_session_alive(self, mock_db, mock_tmux, mock_repo):
        """Stopped session with tmux alive -> tmux_alive=True."""
        session = _make_session_row(status="stopped")
        mock_tmux.has_session = AsyncMock(return_value=True)

        result = await service._check_tmux_alive(mock_db, session)

        assert result.tmux_alive is True
        assert result.status == SessionStatus.stopped

    async def test_stopped_session_lost_auto_repair(
        self, mock_db, mock_tmux, mock_repo
    ):
        """Stopped session with tmux lost -> auto-repair to finished."""
        session = _make_session_row(status="stopped")
        mock_tmux.has_session = AsyncMock(return_value=False)
        mock_repo.update_status = AsyncMock()
        mock_repo.get_by_id = AsyncMock(
            return_value=_make_session_row(status="finished")
        )

        result = await service._check_tmux_alive(mock_db, session)

        assert result.tmux_alive is False
        assert result.status == SessionStatus.finished
        mock_repo.update_status.assert_called_once()
        call_args = mock_repo.update_status.call_args
        assert call_args[0][2] == "finished"
        assert call_args[1]["ended_at"] is not None

    async def test_finished_session_no_check(self, mock_db, mock_tmux, mock_repo):
        """Finished sessions should not check tmux, always tmux_alive=False."""
        session = _make_session_row(status="finished")

        result = await service._check_tmux_alive(mock_db, session)

        assert result.tmux_alive is False
        assert result.status == SessionStatus.finished
        # has_session should NOT be called for finished sessions
        mock_tmux.has_session.assert_not_called()


class TestGetSession:
    """Tests for service.get_session."""

    async def test_get_session_found(self, mock_db, mock_tmux, mock_repo):
        """Should return session with tmux_alive check."""
        session = _make_session_row(status="finished")
        mock_repo.get_by_id = AsyncMock(return_value=session)

        result = await service.get_session(mock_db, "sess-001")

        assert result.id == "sess-001"
        assert result.tmux_alive is False

    async def test_get_session_not_found(self, mock_db, mock_tmux, mock_repo):
        """Should raise SessionNotFound."""
        mock_repo.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(SessionNotFound):
            await service.get_session(mock_db, "nonexistent")


class TestListSessions:
    """Tests for service.list_sessions and list_sessions_by_task."""

    async def test_list_sessions(self, mock_db, mock_tmux, mock_repo):
        """Should return all sessions with tmux_alive checks."""
        sessions = [
            _make_session_row(session_id="s1", status="running"),
            _make_session_row(session_id="s2", status="finished"),
        ]
        mock_repo.get_all = AsyncMock(return_value=sessions)
        mock_tmux.has_session = AsyncMock(return_value=True)

        result = await service.list_sessions(mock_db)

        assert len(result) == 2
        assert result[0].tmux_alive is True  # running + tmux alive
        assert result[1].tmux_alive is False  # finished

    async def test_list_sessions_by_task(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Should return task sessions with tmux_alive checks."""
        task = _make_task()
        mock_task_service.get_task = AsyncMock(return_value=task)
        sessions = [
            _make_session_row(session_id="s1", status="finished"),
        ]
        mock_repo.get_by_task_id = AsyncMock(return_value=sessions)

        result = await service.list_sessions_by_task(mock_db, "task-001")

        assert len(result) == 1
        assert result[0].tmux_alive is False

    async def test_list_sessions_by_task_not_found(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Should raise TaskNotFound when task does not exist."""
        mock_task_service.get_task = AsyncMock(
            side_effect=TaskNotFound("nonexistent-task")
        )

        with pytest.raises(TaskNotFound):
            await service.list_sessions_by_task(mock_db, "nonexistent-task")


class TestFinishSession:
    """Tests for service.finish_session."""

    async def test_finish_running_session(self, mock_db, mock_tmux, mock_repo):
        """Running session -> finished, tmux kill_session called."""
        session = _make_session_row(status="running")
        finished_session = _make_session_row(
            status="finished", ended_at="2026-03-15T12:00:00"
        )
        mock_repo.get_by_id = AsyncMock(return_value=session)
        mock_tmux.has_session = AsyncMock(return_value=True)
        mock_tmux.kill_session = AsyncMock()
        mock_repo.update_status = AsyncMock(return_value=finished_session)

        result = await service.finish_session(mock_db, "sess-001")

        assert result.status == SessionStatus.finished
        assert result.tmux_alive is False
        mock_tmux.kill_session.assert_called_once_with("task-001-1")
        mock_repo.update_status.assert_called_once()
        call_args = mock_repo.update_status.call_args
        assert call_args[0][2] == "finished"
        assert call_args[1]["ended_at"] is not None

    async def test_finish_already_finished(self, mock_db, mock_tmux, mock_repo):
        """Already finished session -> return as-is, no tmux interaction."""
        session = _make_session_row(status="finished", ended_at="2026-03-15T11:00:00")
        mock_repo.get_by_id = AsyncMock(return_value=session)

        result = await service.finish_session(mock_db, "sess-001")

        assert result.status == SessionStatus.finished
        assert result.tmux_alive is False
        mock_tmux.has_session.assert_not_called()
        mock_tmux.kill_session.assert_not_called()
        mock_repo.update_status.assert_not_called()

    async def test_finish_session_not_found(self, mock_db, mock_tmux, mock_repo):
        """Nonexistent session -> SessionNotFound."""
        mock_repo.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(SessionNotFound):
            await service.finish_session(mock_db, "nonexistent")


class TestResume:
    """Tests for service.resume."""

    async def test_resume_normal(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Normal resume: reactivates existing session with --resume flag."""
        source = _make_session_row(
            session_id="sess-001",
            status="finished",
            claude_session_id="claude-uuid-123",
        )
        reactivated = _make_session_row(
            session_id="sess-001",
            status="running",
            claude_session_id="claude-uuid-123",
        )
        task = _make_task(status=TaskStatus.in_progress)

        mock_repo.get_by_id = AsyncMock(side_effect=[source, reactivated])
        mock_task_service.get_task = AsyncMock(return_value=task)
        mock_repo.get_active_by_task = AsyncMock(return_value=None)
        mock_tmux.is_available = AsyncMock(return_value=True)
        mock_repo.reactivate = AsyncMock(return_value=reactivated)
        mock_tmux.new_session_with_resume = AsyncMock()

        result = await service.resume(mock_db, "sess-001")

        assert result.tmux_alive is True
        assert result.id == "sess-001"  # Same session ID reused
        assert result.claude_session_id == "claude-uuid-123"
        mock_repo.reactivate.assert_called_once_with(mock_db, "sess-001")
        mock_tmux.new_session_with_resume.assert_called_once()
        call_args = mock_tmux.new_session_with_resume.call_args
        assert call_args[1]["claude_session_id"] == "claude-uuid-123"

    async def test_resume_todo_task_updates_status(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Resume with todo task should update status to in_progress."""
        source = _make_session_row(
            status="finished", claude_session_id="claude-uuid-123"
        )
        reactivated = _make_session_row(
            status="running", claude_session_id="claude-uuid-123"
        )
        task = _make_task(status=TaskStatus.todo)

        mock_repo.get_by_id = AsyncMock(side_effect=[source, reactivated])
        mock_task_service.get_task = AsyncMock(return_value=task)
        mock_task_service.update_task = AsyncMock()
        mock_repo.get_active_by_task = AsyncMock(return_value=None)
        mock_tmux.is_available = AsyncMock(return_value=True)
        mock_repo.reactivate = AsyncMock(return_value=reactivated)
        mock_tmux.new_session_with_resume = AsyncMock()

        await service.resume(mock_db, "sess-001")

        mock_task_service.update_task.assert_called_once()

    async def test_resume_session_not_found(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Resume nonexistent session -> SessionNotFound."""
        mock_repo.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(SessionNotFound):
            await service.resume(mock_db, "nonexistent")

    async def test_resume_no_claude_session_id(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Resume session without claude_session_id -> SessionNotResumable."""
        source = _make_session_row(status="finished", claude_session_id=None)
        mock_repo.get_by_id = AsyncMock(return_value=source)

        with pytest.raises(SessionNotResumable):
            await service.resume(mock_db, "sess-001")

    async def test_resume_task_done(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Resume when task is done -> TaskNotDispatchable."""
        source = _make_session_row(
            status="finished", claude_session_id="claude-uuid-123"
        )
        task = _make_task(status=TaskStatus.done)
        mock_repo.get_by_id = AsyncMock(return_value=source)
        mock_task_service.get_task = AsyncMock(return_value=task)

        with pytest.raises(TaskNotDispatchable):
            await service.resume(mock_db, "sess-001")

    async def test_resume_active_session_exists(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Resume when active session exists -> ActiveSessionExists."""
        source = _make_session_row(
            status="finished", claude_session_id="claude-uuid-123"
        )
        task = _make_task(status=TaskStatus.in_progress)
        active = _make_session_row(
            session_id="sess-active", tmux_name="task-001-2", status="running"
        )
        mock_repo.get_by_id = AsyncMock(return_value=source)
        mock_task_service.get_task = AsyncMock(return_value=task)
        mock_repo.get_active_by_task = AsyncMock(return_value=active)

        with pytest.raises(ActiveSessionExists):
            await service.resume(mock_db, "sess-001")

    async def test_resume_tmux_failure_compensates(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """When tmux fails during resume, session should be marked finished."""
        source = _make_session_row(
            status="finished", claude_session_id="claude-uuid-123"
        )
        task = _make_task(status=TaskStatus.in_progress)
        mock_repo.get_by_id = AsyncMock(return_value=source)
        mock_task_service.get_task = AsyncMock(return_value=task)
        mock_repo.get_active_by_task = AsyncMock(return_value=None)
        mock_tmux.is_available = AsyncMock(return_value=True)
        mock_repo.reactivate = AsyncMock()
        mock_tmux.new_session_with_resume = AsyncMock(
            side_effect=TmuxCommandFailed("tmux failed")
        )
        mock_repo.update_status = AsyncMock()

        with pytest.raises(TmuxCommandFailed):
            await service.resume(mock_db, "sess-001")

        mock_repo.update_status.assert_called_once()
        call_args = mock_repo.update_status.call_args
        assert call_args[0][2] == "finished"

    async def test_resume_free_session(
        self, mock_db, mock_task_service, mock_tmux, mock_repo
    ):
        """Free session resume: skips task validation."""
        source = _make_session_row(
            session_id="sess-free",
            task_id=None,
            tmux_name="free-1",
            status="finished",
            claude_session_id="claude-free-123",
        )
        reactivated = _make_session_row(
            session_id="sess-free",
            task_id=None,
            tmux_name="free-1",
            status="running",
            claude_session_id="claude-free-123",
        )

        mock_repo.get_by_id = AsyncMock(side_effect=[source, reactivated])
        mock_tmux.is_available = AsyncMock(return_value=True)
        mock_repo.reactivate = AsyncMock(return_value=reactivated)
        mock_tmux.new_session_with_resume = AsyncMock()

        result = await service.resume(mock_db, "sess-free")

        assert result.tmux_alive is True
        assert result.id == "sess-free"
        # Task service should NOT be called
        mock_task_service.get_task.assert_not_called()
        mock_repo.reactivate.assert_called_once_with(mock_db, "sess-free")


class TestCreateFreeSession:
    """Tests for service.create_free_session."""

    async def test_create_free_session_normal(self, mock_db, mock_tmux, mock_repo):
        """Normal free session creation."""
        mock_tmux.is_available = AsyncMock(return_value=True)
        mock_repo.max_free_session_number = AsyncMock(return_value=2)
        mock_repo.insert = AsyncMock(
            return_value=_make_session_row(
                session_id="sess-free",
                task_id=None,
                tmux_name="free-3",
            )
        )
        mock_tmux.new_session = AsyncMock()
        mock_repo.get_by_id = AsyncMock(
            return_value=_make_session_row(
                session_id="sess-free",
                task_id=None,
                tmux_name="free-3",
            )
        )

        result = await service.create_free_session(mock_db)

        assert result.tmux_alive is True
        assert result.tmux_name == "free-3"
        assert result.task_id is None

        # Verify insert called with session_type='free'
        insert_call = mock_repo.insert.call_args
        assert insert_call[1]["session_type"] == "free"

        # Verify no wait_for_ready or send_text_via_buffer
        mock_tmux.wait_for_ready.assert_not_called()
        mock_tmux.send_text_via_buffer.assert_not_called()

    async def test_create_free_session_tmux_not_available(
        self, mock_db, mock_tmux, mock_repo
    ):
        """Should raise TmuxCommandFailed when tmux is not available."""
        mock_tmux.is_available = AsyncMock(return_value=False)

        with pytest.raises(TmuxCommandFailed):
            await service.create_free_session(mock_db)

    async def test_create_free_session_tmux_failure_compensates(
        self, mock_db, mock_tmux, mock_repo
    ):
        """When tmux new_session fails, session should be marked as finished."""
        mock_tmux.is_available = AsyncMock(return_value=True)
        mock_repo.max_free_session_number = AsyncMock(return_value=0)
        mock_repo.insert = AsyncMock(
            return_value=_make_session_row(
                session_id="sess-free", task_id=None, tmux_name="free-1"
            )
        )
        mock_tmux.new_session = AsyncMock(side_effect=TmuxCommandFailed("tmux failed"))
        mock_repo.update_status = AsyncMock()

        with pytest.raises(TmuxCommandFailed):
            await service.create_free_session(mock_db)

        mock_repo.update_status.assert_called_once()
        call_args = mock_repo.update_status.call_args
        assert call_args[0][2] == "finished"


class TestListFreeSessions:
    """Tests for service.list_free_sessions."""

    async def test_list_free_sessions(self, mock_db, mock_tmux, mock_repo):
        """Should return free sessions with tmux_alive checks."""
        sessions = [
            _make_session_row(
                session_id="s1", task_id=None, tmux_name="free-1", status="running"
            ),
            _make_session_row(
                session_id="s2", task_id=None, tmux_name="free-2", status="finished"
            ),
        ]
        mock_repo.get_free_sessions = AsyncMock(return_value=sessions)
        mock_tmux.has_session = AsyncMock(return_value=True)

        result = await service.list_free_sessions(mock_db)

        assert len(result) == 2
        assert result[0].tmux_alive is True  # running + tmux alive
        assert result[1].tmux_alive is False  # finished
