"""Tests for hooks router."""

from unittest.mock import AsyncMock, patch

from app.event_bus import EventBus, SessionStatusChanged
from app.hooks.router import _process_hook


def _make_session(
    session_id: str = "sess-001",
    task_id: str = "task-001",
    tmux_name: str = "task-001-1",
    status: str = "running",
) -> dict:
    return {
        "id": session_id,
        "task_id": task_id,
        "tmux_name": tmux_name,
        "status": status,
    }


def _make_task(task_id: str = "task-001", title: str = "Test Task") -> dict:
    return {"id": task_id, "title": title}


class TestProcessHookStop:
    @patch("app.hooks.router.notifier")
    @patch("app.hooks.router.event_bus", new_callable=EventBus)
    @patch("app.hooks.router.task_repository")
    @patch("app.hooks.router.session_repository")
    async def test_transitions_to_stopped_with_notification(
        self,
        mock_session_repo: AsyncMock,
        mock_task_repo: AsyncMock,
        mock_bus: EventBus,
        mock_notifier: AsyncMock,
    ) -> None:
        db = AsyncMock()
        mock_session_repo.get_by_id = AsyncMock(
            return_value=_make_session(status="running")
        )
        mock_session_repo.update_status = AsyncMock(return_value=None)
        mock_task_repo.get_by_id = AsyncMock(return_value=_make_task())
        mock_notifier.send_macos_notification = AsyncMock()
        queue = mock_bus.subscribe()

        result = await _process_hook(db, "sess-001", "stopped", notify=True)

        assert result.status == "ok"
        mock_session_repo.update_status.assert_awaited_once()
        call_args = mock_session_repo.update_status.call_args
        assert call_args[0] == (db, "sess-001", "stopped")
        assert call_args[1]["ended_at"] is None

        mock_notifier.send_macos_notification.assert_awaited_once_with(
            "Test Task", "task-001-1", status="stopped"
        )

        event = queue.get_nowait()
        assert isinstance(event, SessionStatusChanged)
        assert event.session_id == "sess-001"
        assert event.task_id == "task-001"
        assert event.new_status == "stopped"

    @patch("app.hooks.router.event_bus", new_callable=EventBus)
    @patch("app.hooks.router.session_repository")
    async def test_transitions_to_finished(
        self, mock_session_repo: AsyncMock, mock_bus: EventBus
    ) -> None:
        db = AsyncMock()
        mock_session_repo.get_by_id = AsyncMock(
            return_value=_make_session(status="running")
        )
        mock_session_repo.update_status = AsyncMock(return_value=None)
        queue = mock_bus.subscribe()

        result = await _process_hook(db, "sess-001", "finished")

        assert result.status == "ok"
        mock_session_repo.update_status.assert_awaited_once()
        call_args = mock_session_repo.update_status.call_args
        assert call_args[0] == (db, "sess-001", "finished")
        assert call_args[1]["ended_at"] is not None

        event = queue.get_nowait()
        assert isinstance(event, SessionStatusChanged)
        assert event.session_id == "sess-001"
        assert event.task_id == "task-001"
        assert event.new_status == "finished"

    @patch("app.hooks.router.event_bus", new_callable=EventBus)
    @patch("app.hooks.router.session_repository")
    async def test_session_not_found_returns_ok(
        self, mock_session_repo: AsyncMock, mock_bus: EventBus
    ) -> None:
        db = AsyncMock()
        mock_session_repo.get_by_id = AsyncMock(return_value=None)

        result = await _process_hook(db, "unknown-sess", "finished")

        assert result.status == "ok"
        mock_session_repo.update_status = AsyncMock()
        mock_session_repo.update_status.assert_not_awaited()

    @patch("app.hooks.router.event_bus", new_callable=EventBus)
    @patch("app.hooks.router.session_repository")
    async def test_idempotent_same_status(
        self, mock_session_repo: AsyncMock, mock_bus: EventBus
    ) -> None:
        db = AsyncMock()
        mock_session_repo.get_by_id = AsyncMock(
            return_value=_make_session(status="stopped")
        )
        mock_session_repo.update_status = AsyncMock()

        result = await _process_hook(db, "sess-001", "stopped")

        assert result.status == "ok"
        mock_session_repo.update_status.assert_not_awaited()


class TestProcessHookNotification:
    @patch("app.hooks.router.notifier")
    @patch("app.hooks.router.event_bus", new_callable=EventBus)
    @patch("app.hooks.router.task_repository")
    @patch("app.hooks.router.session_repository")
    async def test_transitions_to_suspended_with_notification(
        self,
        mock_session_repo: AsyncMock,
        mock_task_repo: AsyncMock,
        mock_bus: EventBus,
        mock_notifier: AsyncMock,
    ) -> None:
        db = AsyncMock()
        mock_session_repo.get_by_id = AsyncMock(
            return_value=_make_session(status="running")
        )
        mock_session_repo.update_status = AsyncMock(return_value=None)
        mock_task_repo.get_by_id = AsyncMock(return_value=_make_task())
        mock_notifier.send_macos_notification = AsyncMock()
        queue = mock_bus.subscribe()

        result = await _process_hook(db, "sess-001", "suspended", notify=True)

        assert result.status == "ok"
        mock_session_repo.update_status.assert_awaited_once()
        call_args = mock_session_repo.update_status.call_args
        assert call_args[0] == (db, "sess-001", "suspended")
        assert call_args[1]["ended_at"] is None

        mock_notifier.send_macos_notification.assert_awaited_once_with(
            "Test Task", "task-001-1", status="suspended"
        )

        event = queue.get_nowait()
        assert isinstance(event, SessionStatusChanged)
        assert event.new_status == "suspended"

    @patch("app.hooks.router.notifier")
    @patch("app.hooks.router.event_bus", new_callable=EventBus)
    @patch("app.hooks.router.task_repository")
    @patch("app.hooks.router.session_repository")
    async def test_notification_uses_task_id_when_task_not_found(
        self,
        mock_session_repo: AsyncMock,
        mock_task_repo: AsyncMock,
        mock_bus: EventBus,
        mock_notifier: AsyncMock,
    ) -> None:
        db = AsyncMock()
        mock_session_repo.get_by_id = AsyncMock(
            return_value=_make_session(status="running")
        )
        mock_session_repo.update_status = AsyncMock(return_value=None)
        mock_task_repo.get_by_id = AsyncMock(return_value=None)
        mock_notifier.send_macos_notification = AsyncMock()

        await _process_hook(db, "sess-001", "suspended", notify=True)

        mock_notifier.send_macos_notification.assert_awaited_once_with(
            "task-001", "task-001-1", status="suspended"
        )


class TestProcessHookUserPromptSubmit:
    @patch("app.hooks.router.event_bus", new_callable=EventBus)
    @patch("app.hooks.router.session_repository")
    async def test_transitions_to_running(
        self, mock_session_repo: AsyncMock, mock_bus: EventBus
    ) -> None:
        db = AsyncMock()
        mock_session_repo.get_by_id = AsyncMock(
            return_value=_make_session(status="suspended")
        )
        mock_session_repo.update_status = AsyncMock(return_value=None)
        queue = mock_bus.subscribe()

        result = await _process_hook(db, "sess-001", "running")

        assert result.status == "ok"
        mock_session_repo.update_status.assert_awaited_once()
        call_args = mock_session_repo.update_status.call_args
        assert call_args[0] == (db, "sess-001", "running")
        assert call_args[1]["ended_at"] is None

        event = queue.get_nowait()
        assert isinstance(event, SessionStatusChanged)
        assert event.new_status == "running"

    @patch("app.hooks.router.event_bus", new_callable=EventBus)
    @patch("app.hooks.router.session_repository")
    async def test_idempotent_already_running(
        self, mock_session_repo: AsyncMock, mock_bus: EventBus
    ) -> None:
        db = AsyncMock()
        mock_session_repo.get_by_id = AsyncMock(
            return_value=_make_session(status="running")
        )
        mock_session_repo.update_status = AsyncMock()

        result = await _process_hook(db, "sess-001", "running")

        assert result.status == "ok"
        mock_session_repo.update_status.assert_not_awaited()
