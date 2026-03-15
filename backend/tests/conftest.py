from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.connection import init_db


@pytest.fixture
async def db_path(tmp_path: Path) -> Path:
    """Return a temporary DB path and run init_db on it."""
    path = tmp_path / "test.sqlite"
    await init_db(db_path=path)
    return path


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Provide an httpx AsyncClient bound to the FastAPI app."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
