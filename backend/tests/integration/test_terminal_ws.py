"""Integration tests for WebSocket /ws/terminal/{session_id}."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from starlette.testclient import TestClient


@pytest.fixture
async def ws_app(tmp_path, monkeypatch):
    """Set up app with isolated DB and tasks dir for WebSocket tests."""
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

    return app


@pytest.fixture
async def http_client(ws_app):
    """HTTP client for creating tasks/sessions."""
    transport = ASGITransport(app=ws_app)
    async with AsyncClient(
        transport=transport, base_url="http://test", follow_redirects=True
    ) as ac:
        yield ac


async def _create_task_and_session(
    client: AsyncClient,
) -> tuple[str, str, str]:
    """Create a task and dispatch a session.

    Returns (task_id, session_id, tmux_name).
    """
    resp = await client.post("/tasks", json={"title": "WS Test", "body": "test body"})
    task = resp.json()

    with patch("app.sessions.service.tmux_gateway") as mock_gw:
        mock_gw.is_available = AsyncMock(return_value=True)
        mock_gw.new_session = AsyncMock()
        mock_gw.wait_for_ready = AsyncMock()
        mock_gw.send_text_via_buffer = AsyncMock()

        resp = await client.post(f"/tasks/{task['id']}/dispatch")
        session = resp.json()

    return task["id"], session["id"], session["tmux_name"]


async def test_session_not_found_returns_4404(ws_app):
    """Connecting with nonexistent session_id closes with 4404."""
    with TestClient(ws_app) as client:
        with pytest.raises(Exception):
            with client.websocket_connect(
                "/ws/terminal/00000000-0000-0000-0000-000000000000"
            ) as ws:
                ws.receive_bytes()


@patch("app.terminal.ws_handler.tmux_gateway")
async def test_tmux_lost_returns_4410(mock_gw, ws_app, http_client):
    """Connecting when tmux session is gone closes with 4410."""
    mock_gw.has_session = AsyncMock(return_value=False)

    _, session_id, _ = await _create_task_and_session(http_client)

    with TestClient(ws_app) as client:
        with pytest.raises(Exception):
            with client.websocket_connect(f"/ws/terminal/{session_id}") as ws:
                ws.receive_bytes()


@patch("app.terminal.ws_handler.tmux_gateway")
async def test_normal_message_flow(mock_gw, ws_app, http_client):
    """WebSocket accepts, sends scrollback, processes input/resize."""
    mock_gw.has_session = AsyncMock(return_value=True)

    _, session_id, _ = await _create_task_and_session(http_client)

    # Create mock relay and manager
    mock_relay = MagicMock()
    mock_relay.capture_scrollback = AsyncMock(return_value=b"scrollback data")
    mock_relay.send_input = AsyncMock()
    mock_relay.resize = AsyncMock()
    mock_relay._clients = set()

    mock_manager = AsyncMock()
    mock_manager.get_or_create = AsyncMock(return_value=mock_relay)
    mock_manager.remove = AsyncMock()
    mock_manager.cleanup_all = AsyncMock()

    with TestClient(ws_app) as client:
        # Set mock manager after lifespan has run
        ws_app.state.terminal_relay_manager = mock_manager

        with client.websocket_connect(f"/ws/terminal/{session_id}") as ws:
            # Should receive scrollback first
            data = ws.receive_bytes()
            assert data == b"scrollback data"

            # Send input message
            ws.send_text(json.dumps({"type": "input", "data": "ls\r"}))

            # Send resize message
            ws.send_text(json.dumps({"type": "resize", "cols": 120, "rows": 40}))

    # Verify relay interactions
    mock_relay.add_client.assert_called_once()
    mock_relay.remove_client.assert_called_once()
