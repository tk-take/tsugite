"""Integration tests for session API endpoints."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def session_client(tmp_path, monkeypatch):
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


def _mock_tmux():
    """Return a patch context that mocks all tmux_gateway functions."""
    mock_gw = AsyncMock()
    mock_gw.is_available = AsyncMock(return_value=True)
    mock_gw.new_session = AsyncMock()
    mock_gw.send_keys = AsyncMock()
    mock_gw.send_text_via_buffer = AsyncMock()
    mock_gw.has_session = AsyncMock(return_value=True)
    return mock_gw


async def _create_task(client: AsyncClient, title: str = "Test Task") -> dict:
    """Helper to create a task and return its data."""
    resp = await client.post(
        "/tasks", json={"title": title, "body": "Task body content"}
    )
    assert resp.status_code == 201
    return resp.json()


# --- POST /tasks/{task_id}/dispatch ---


async def test_dispatch_creates_session(session_client):
    """POST /tasks/{task_id}/dispatch -> 201 + session info."""
    task = await _create_task(session_client)

    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)
        mock_gw.new_session = AsyncMock()
        mock_gw.send_keys = AsyncMock()
        mock_gw.send_text_via_buffer = AsyncMock()

        resp = await session_client.post(f"/tasks/{task['id']}/dispatch")

    assert resp.status_code == 201
    data = resp.json()
    assert data["task_id"] == task["id"]
    assert data["status"] == "running"
    assert data["tmux_name"] == f"{task['id']}-1"
    assert data["tmux_alive"] is True
    assert data["ended_at"] is None
    assert "id" in data
    assert "started_at" in data


async def test_dispatch_task_not_found(session_client):
    """POST /tasks/{task_id}/dispatch with nonexistent task -> 404."""
    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)

        resp = await session_client.post("/tasks/task-999/dispatch")

    assert resp.status_code == 404
    data = resp.json()
    assert data["error"] == "TASK_NOT_FOUND"


async def test_dispatch_task_not_dispatchable(session_client):
    """POST dispatch for a done task -> 409 TASK_NOT_DISPATCHABLE."""
    task = await _create_task(session_client)

    # Set task to done
    await session_client.patch(f"/tasks/{task['id']}", json={"status": "done"})

    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)

        resp = await session_client.post(f"/tasks/{task['id']}/dispatch")

    assert resp.status_code == 409
    data = resp.json()
    assert data["error"] == "TASK_NOT_DISPATCHABLE"


async def test_dispatch_active_session_exists(session_client):
    """POST dispatch when active session already exists -> 409."""
    task = await _create_task(session_client)

    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)
        mock_gw.new_session = AsyncMock()
        mock_gw.send_keys = AsyncMock()
        mock_gw.send_text_via_buffer = AsyncMock()

        # First dispatch succeeds
        resp1 = await session_client.post(f"/tasks/{task['id']}/dispatch")
        assert resp1.status_code == 201

        # Second dispatch should fail
        resp2 = await session_client.post(f"/tasks/{task['id']}/dispatch")

    assert resp2.status_code == 409
    data = resp2.json()
    assert data["error"] == "ACTIVE_SESSION_EXISTS"


# --- GET /sessions ---


async def test_list_sessions(session_client):
    """GET /sessions -> 200 + session list."""
    task = await _create_task(session_client)

    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)
        mock_gw.new_session = AsyncMock()
        mock_gw.send_keys = AsyncMock()
        mock_gw.send_text_via_buffer = AsyncMock()
        mock_gw.has_session = AsyncMock(return_value=True)

        await session_client.post(f"/tasks/{task['id']}/dispatch")

        resp = await session_client.get("/sessions")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["task_id"] == task["id"]
    assert data[0]["tmux_alive"] is True


# --- GET /sessions/{session_id} ---


async def test_get_session_detail(session_client):
    """GET /sessions/{id} -> 200 + session detail."""
    task = await _create_task(session_client)

    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)
        mock_gw.new_session = AsyncMock()
        mock_gw.send_keys = AsyncMock()
        mock_gw.send_text_via_buffer = AsyncMock()
        mock_gw.has_session = AsyncMock(return_value=True)

        dispatch_resp = await session_client.post(f"/tasks/{task['id']}/dispatch")
        session_id = dispatch_resp.json()["id"]

        resp = await session_client.get(f"/sessions/{session_id}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == session_id
    assert data["task_id"] == task["id"]
    assert data["tmux_alive"] is True


async def test_get_session_not_found(session_client):
    """GET /sessions/{id} with nonexistent session -> 404."""
    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.has_session = AsyncMock(return_value=False)

        resp = await session_client.get(
            "/sessions/00000000-0000-0000-0000-000000000000"
        )

    assert resp.status_code == 404
    data = resp.json()
    assert data["error"] == "SESSION_NOT_FOUND"


# --- GET /tasks/{task_id}/sessions ---


async def test_list_sessions_by_task(session_client):
    """GET /tasks/{task_id}/sessions -> 200 + task session history."""
    task = await _create_task(session_client)

    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)
        mock_gw.new_session = AsyncMock()
        mock_gw.send_keys = AsyncMock()
        mock_gw.send_text_via_buffer = AsyncMock()
        mock_gw.has_session = AsyncMock(return_value=True)

        await session_client.post(f"/tasks/{task['id']}/dispatch")

        resp = await session_client.get(f"/tasks/{task['id']}/sessions")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["task_id"] == task["id"]


# --- POST /sessions/{session_id}/finish ---


async def test_finish_session(session_client):
    """POST /sessions/{id}/finish -> 200 + finished session."""
    task = await _create_task(session_client)

    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)
        mock_gw.new_session = AsyncMock()
        mock_gw.send_keys = AsyncMock()
        mock_gw.send_text_via_buffer = AsyncMock()
        mock_gw.has_session = AsyncMock(return_value=True)
        mock_gw.kill_session = AsyncMock()

        dispatch_resp = await session_client.post(f"/tasks/{task['id']}/dispatch")
        session_id = dispatch_resp.json()["id"]

        resp = await session_client.post(f"/sessions/{session_id}/finish")

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == session_id
    assert data["status"] == "finished"
    assert data["tmux_alive"] is False
    assert data["ended_at"] is not None


async def test_finish_session_not_found(session_client):
    """POST /sessions/{id}/finish with nonexistent session -> 404."""
    resp = await session_client.post(
        "/sessions/00000000-0000-0000-0000-000000000000/finish"
    )

    assert resp.status_code == 404
    data = resp.json()
    assert data["error"] == "SESSION_NOT_FOUND"
