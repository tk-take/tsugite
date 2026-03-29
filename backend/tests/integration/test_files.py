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


# --- GET /files/tree ---


async def test_tree_root(files_client, taskbase_dir):
    """GET /files/tree without path -> list taskbase root."""
    (taskbase_dir / "aaa.md").write_text("a", encoding="utf-8")
    (taskbase_dir / "subdir").mkdir()
    (taskbase_dir / ".hidden").write_text("h", encoding="utf-8")

    resp = await files_client.get("/files/tree")

    assert resp.status_code == 200
    data = resp.json()
    names = [e["name"] for e in data]
    assert "subdir" in names
    assert "aaa.md" in names
    assert ".hidden" not in names
    # ディレクトリが先にソートされる
    dir_idx = names.index("subdir")
    file_idx = names.index("aaa.md")
    assert dir_idx < file_idx


async def test_tree_subdir(files_client, taskbase_dir):
    """GET /files/tree?path=sub -> list subdirectory."""
    sub = taskbase_dir / "sub"
    sub.mkdir()
    (sub / "file.txt").write_text("x", encoding="utf-8")

    resp = await files_client.get("/files/tree", params={"path": "sub"})

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["name"] == "file.txt"
    assert data[0]["type"] == "file"
    assert data[0]["path"] == "sub/file.txt"


async def test_tree_traversal_rejected(files_client, taskbase_dir):
    """GET /files/tree?path=../.. -> 403."""
    resp = await files_client.get("/files/tree", params={"path": "../.."})

    assert resp.status_code == 403


async def test_tree_not_found(files_client, taskbase_dir):
    """GET /files/tree?path=nonexistent -> 404."""
    resp = await files_client.get("/files/tree", params={"path": "nonexistent"})

    assert resp.status_code == 404


async def test_tree_symlink_outside_excluded(files_client, taskbase_dir, tmp_path):
    """Symlink pointing outside taskbase should be excluded from tree."""
    outside = tmp_path / "outside"
    outside.mkdir()
    (taskbase_dir / "link").symlink_to(outside)
    (taskbase_dir / "real.txt").write_text("ok", encoding="utf-8")

    resp = await files_client.get("/files/tree")

    assert resp.status_code == 200
    names = [e["name"] for e in resp.json()]
    assert "link" not in names
    assert "real.txt" in names


async def test_get_file_binary_returns_422(files_client, taskbase_dir):
    """GET /files?path=binary.bin -> 422 for non-UTF-8 file."""
    (taskbase_dir / "binary.bin").write_bytes(b"\x80\x81\x82\xff")

    resp = await files_client.get("/files/", params={"path": "binary.bin"})

    assert resp.status_code == 422
