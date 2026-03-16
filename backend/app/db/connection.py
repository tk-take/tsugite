import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent

DB_PATH = Path(
    os.environ.get("TSUGITE_DB_PATH", str(_PROJECT_ROOT / "taskbase" / "db.sqlite"))
)


async def init_db(db_path: Path | None = None) -> None:
    """Create DB directory and run migrations in filename order.

    Uses a schema_migrations table to track which migrations have been applied,
    so each migration runs at most once.
    """
    path = (db_path or DB_PATH).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)

    migrations_dir = Path(__file__).parent / "migrations"
    sql_files = sorted(migrations_dir.glob("*.sql"))

    async with aiosqlite.connect(path) as db:
        await db.executescript(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "  filename TEXT PRIMARY KEY,"
            "  applied_at TEXT NOT NULL DEFAULT (datetime('now'))"
            ");"
        )

        for sql_file in sql_files:
            cursor = await db.execute(
                "SELECT 1 FROM schema_migrations WHERE filename = ?",
                (sql_file.name,),
            )
            if await cursor.fetchone():
                continue

            sql = sql_file.read_text(encoding="utf-8")
            await db.executescript(sql)
            await db.execute(
                "INSERT INTO schema_migrations (filename) VALUES (?)",
                (sql_file.name,),
            )
            await db.commit()


@asynccontextmanager
async def get_db(
    db_path: Path | None = None,
) -> AsyncIterator[aiosqlite.Connection]:
    """Yield an aiosqlite connection. Use as FastAPI Depends."""
    path = (db_path or DB_PATH).expanduser()
    async with aiosqlite.connect(path) as db:
        db.row_factory = aiosqlite.Row
        yield db
