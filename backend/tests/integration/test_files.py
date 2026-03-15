"""Integration tests for files API endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def files_client(tmp_path, monkeypatch):
    """Provide a client with isolated taskbase dir."""
    taskbase_dir = tmp_path / "taskbase"
    taskbase_dir.mkdir()

    import app.config

    monkeypatch.setattr(app.config, "TASKBASE_DIR", taskbase_dir)

    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test", follow_redirects=True
    ) as ac:
        yield ac


@pytest.fixture
def taskbase_dir(tmp_path):
    """Return the taskbase dir path (same as used in files_client)."""
    return tmp_path / "taskbase"


# --- GET /files?path=... ---


async def test_get_file_success(files_client, taskbase_dir):
    """GET /files?path=... with valid file -> 200 + content."""
    sub = taskbase_dir / "docs"
    sub.mkdir()
    md_file = sub / "design.md"
    md_file.write_text("# Design\n\nHello world", encoding="utf-8")

    resp = await files_client.get("/files/", params={"path": "docs/design.md"})

    assert resp.status_code == 200
    data = resp.json()
    assert data["path"] == "docs/design.md"
    assert data["content"] == "# Design\n\nHello world"


async def test_get_file_traversal_rejected(files_client, taskbase_dir):
    """GET /files?path=../etc/passwd -> 403."""
    resp = await files_client.get("/files/", params={"path": "../etc/passwd"})

    assert resp.status_code == 403


async def test_get_file_traversal_nested(files_client, taskbase_dir):
    """GET /files?path=docs/../../etc/passwd -> 403."""
    resp = await files_client.get("/files/", params={"path": "docs/../../etc/passwd"})

    assert resp.status_code == 403


async def test_get_file_not_found(files_client, taskbase_dir):
    """GET /files?path=nonexistent.md -> 404."""
    resp = await files_client.get("/files/", params={"path": "nonexistent.md"})

    assert resp.status_code == 404


async def test_get_file_directory_returns_404(files_client, taskbase_dir):
    """GET /files?path=somedir (directory, not file) -> 404."""
    (taskbase_dir / "somedir").mkdir()

    resp = await files_client.get("/files/", params={"path": "somedir"})

    assert resp.status_code == 404


async def test_get_file_no_path_param(files_client):
    """GET /files/ without path param -> 422 (FastAPI validation)."""
    resp = await files_client.get("/files/")

    assert resp.status_code == 422
