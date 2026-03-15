"""Tests for tasks.md_store."""

from app.tasks import md_store


def test_create_and_read_full(tmp_path):
    path = md_store.create(
        tmp_path,
        id="task-001",
        title="Test Task",
        priority="high",
        tags=["backend"],
        body="## Description\nSome content",
    )
    assert path.exists()
    assert path.name == "task-001.md"

    data = md_store.read_full(path)
    assert data is not None
    assert data["id"] == "task-001"
    assert data["title"] == "Test Task"
    assert data["priority"] == "high"
    assert data["tags"] == ["backend"]
    assert "Some content" in data["body"]


def test_read_frontmatter(tmp_path):
    path = md_store.create(tmp_path, id="task-001", title="T", body="body text")
    fm = md_store.read_frontmatter(path)
    assert fm is not None
    assert fm["id"] == "task-001"
    assert "body" not in fm


def test_read_missing_file():
    assert md_store.read_full("/nonexistent/path.md") is None
    assert md_store.read_frontmatter("/nonexistent/path.md") is None


def test_exists(tmp_path):
    path = md_store.create(tmp_path, id="task-001", title="T")
    assert md_store.exists(path) is True
    assert md_store.exists("/nonexistent/path.md") is False


def test_delete(tmp_path):
    path = md_store.create(tmp_path, id="task-001", title="T")
    assert md_store.delete(path) is True
    assert not path.exists()
    assert md_store.delete(path) is False
