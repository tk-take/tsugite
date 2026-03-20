"""Integration tests for hooks API endpoints."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def hook_client(tmp_path, monkeypatch):
    """Provide a client with isolated DB, tasks dir, and mocked tmux."""
    db_path = tmp_path / "test.sqlite"
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()

    import app.config
    import app.db.connection

    monkeypatch.setattr(app.config, "TASKS_DIR", tasks_dir)
    monkeypatch.setattr(app.db.connection, "DB_PATH", db_path)

    from app.db.connection import init_db

    await init_db(db_path=db_path)

    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test", follow_redirects=True
    ) as ac:
        yield ac


async def _create_task_and_session(client: AsyncClient) -> tuple[dict, dict]:
    """Create a task and dispatch a session, returning both."""
    resp = await client.post("/tasks", json={"title": "Hook Test Task", "body": "body"})
    assert resp.status_code == 201
    task = resp.json()

    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)
        mock_gw.new_session = AsyncMock()
        mock_gw.wait_for_ready = AsyncMock()
        mock_gw.send_text_via_buffer = AsyncMock()

        resp = await client.post(f"/tasks/{task['id']}/dispatch")

    assert resp.status_code == 201
    session = resp.json()
    return task, session


# --- POST /hooks/stop ---


async def test_hook_stop_sets_stopped_with_notification(hook_client):
    """POST /hooks/stop -> session status becomes stopped, notification sent."""
    _, session = await _create_task_and_session(hook_client)

    with patch("app.hooks.notifier.asyncio.create_subprocess_exec") as mock_exec:
        mock_proc = AsyncMock()
        mock_proc.returncode = 0
        mock_proc.communicate = AsyncMock(return_value=(b"", b""))
        mock_exec.return_value = mock_proc

        resp = await hook_client.post("/hooks/stop", json={"session_id": session["id"]})

        # Verify notification was sent with stopped title
        mock_exec.assert_called_once()
        call_args = mock_exec.call_args
        assert call_args[0][2] == "tsugite: ユーザー確認待ち"

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

    # Verify session was updated in DB
    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.has_session = AsyncMock(return_value=True)
        detail = await hook_client.get(f"/sessions/{session['id']}")

    assert detail.status_code == 200
    data = detail.json()
    assert data["status"] == "stopped"
    assert data["ended_at"] is None


# --- POST /hooks/notification ---


async def test_hook_notification_suspends_session(hook_client):
    """POST /hooks/notification -> session status becomes suspended."""
    _, session = await _create_task_and_session(hook_client)

    with patch("app.hooks.notifier.asyncio.create_subprocess_exec") as mock_exec:
        mock_proc = AsyncMock()
        mock_proc.returncode = 0
        mock_proc.communicate = AsyncMock(return_value=(b"", b""))
        mock_exec.return_value = mock_proc

        resp = await hook_client.post(
            "/hooks/notification", json={"session_id": session["id"]}
        )

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

    # Verify session was updated in DB (mock tmux alive to prevent auto-repair)
    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.has_session = AsyncMock(return_value=True)
        detail = await hook_client.get(f"/sessions/{session['id']}")

    assert detail.status_code == 200
    data = detail.json()
    assert data["status"] == "suspended"


# --- POST /hooks/user-prompt-submit ---


async def test_hook_user_prompt_submit_resumes_session(hook_client):
    """POST /hooks/user-prompt-submit -> session status becomes running."""
    _, session = await _create_task_and_session(hook_client)

    # First suspend the session via notification hook
    with patch("app.hooks.notifier.asyncio.create_subprocess_exec") as mock_exec:
        mock_proc = AsyncMock()
        mock_proc.returncode = 0
        mock_proc.communicate = AsyncMock(return_value=(b"", b""))
        mock_exec.return_value = mock_proc

        await hook_client.post(
            "/hooks/notification", json={"session_id": session["id"]}
        )

    # Now resume via user-prompt-submit
    resp = await hook_client.post(
        "/hooks/user-prompt-submit",
        json={"session_id": session["id"]},
    )

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

    # Verify session was updated in DB (mock tmux alive to prevent auto-repair)
    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.has_session = AsyncMock(return_value=True)
        detail = await hook_client.get(f"/sessions/{session['id']}")

    assert detail.status_code == 200
    data = detail.json()
    assert data["status"] == "running"


# --- Unknown session ---


async def test_hook_unknown_session_returns_ok(hook_client):
    """POST /hooks/* with nonexistent session_id -> 200 ok."""
    fake_id = "00000000-0000-0000-0000-000000000000"

    for endpoint in ["/hooks/stop", "/hooks/notification", "/hooks/user-prompt-submit"]:
        resp = await hook_client.post(endpoint, json={"session_id": fake_id})
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}
