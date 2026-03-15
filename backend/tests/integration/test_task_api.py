"""Integration tests for task API endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def task_client(tmp_path, monkeypatch):
    """Provide a client with isolated DB and tasks dir."""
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


async def test_create_task(task_client):
    resp = await task_client.post(
        "/tasks",
        json={"title": "Test Task", "body": "Details", "tags": ["api"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["id"] == "task-001"
    assert data["title"] == "Test Task"
    assert data["body"] == "Details"
    assert data["status"] == "todo"
    assert data["tags"] == ["api"]


async def test_list_tasks(task_client):
    await task_client.post("/tasks", json={"title": "A"})
    await task_client.post("/tasks", json={"title": "B"})

    resp = await task_client.get("/tasks")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2


async def test_list_tasks_filter_by_status(task_client):
    await task_client.post("/tasks", json={"title": "A"})
    resp = await task_client.get("/tasks", params={"status": "done"})
    assert resp.status_code == 200
    assert len(resp.json()) == 0

    resp = await task_client.get("/tasks", params={"status": "todo"})
    assert resp.status_code == 200
    assert len(resp.json()) == 1


async def test_get_task_detail(task_client):
    create_resp = await task_client.post(
        "/tasks", json={"title": "Detail Test", "body": "Full body"}
    )
    task_id = create_resp.json()["id"]

    resp = await task_client.get(f"/tasks/{task_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == task_id
    assert "Full body" in data["body"]


async def test_get_task_not_found(task_client):
    resp = await task_client.get("/tasks/task-999")
    assert resp.status_code == 404
    data = resp.json()
    assert data["error"] == "TASK_NOT_FOUND"


async def test_update_task(task_client):
    create_resp = await task_client.post("/tasks", json={"title": "Update Me"})
    task_id = create_resp.json()["id"]

    resp = await task_client.patch(f"/tasks/{task_id}", json={"status": "done"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "done"


async def test_update_task_not_found(task_client):
    resp = await task_client.patch("/tasks/task-999", json={"status": "done"})
    assert resp.status_code == 404


async def test_update_invalid_status(task_client):
    create_resp = await task_client.post("/tasks", json={"title": "T"})
    task_id = create_resp.json()["id"]

    resp = await task_client.patch(f"/tasks/{task_id}", json={"status": "invalid"})
    assert resp.status_code == 422


async def test_auto_increment_ids(task_client):
    r1 = await task_client.post("/tasks", json={"title": "First"})
    r2 = await task_client.post("/tasks", json={"title": "Second"})
    r3 = await task_client.post("/tasks", json={"title": "Third"})
    assert r1.json()["id"] == "task-001"
    assert r2.json()["id"] == "task-002"
    assert r3.json()["id"] == "task-003"
