# Design: プロジェクト基盤セットアップ

## Architecture Decision

architecture.md §5.4 のディレクトリ構成に従い、backend/ と frontend/ を分離して配置する。

## ディレクトリ構成

```
tsugite/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app, lifespan, CORS
│   │   └── db/
│   │       ├── __init__.py
│   │       ├── connection.py    # aiosqlite接続管理
│   │       └── migrations/
│   │           └── 001_init.sql # 初期スキーマ
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py
│   │   └── test_health.py
│   └── pyproject.toml           # 依存 + ruff設定
│
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── postcss.config.mjs
│   └── biome.json
│
├── CLAUDE.md
└── docs/
```

## Backend詳細

### main.py

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.db.connection import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield

app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], ...)

@app.get("/health")
async def health():
    return {"status": "ok"}
```

### db/connection.py

- `DB_PATH = ~/.task-manager/db.sqlite`
- `init_db()`: ディレクトリ作成 → SQLite接続 → migrations/*.sql を順番に実行
- `get_db()`: aiosqliteコネクションを返すasync context manager（Depends用）

### db/migrations/

マイグレーション実行の枠組みのみ用意。`init_db()` が `migrations/` 配下の `.sql` ファイルをファイル名順に実行する仕組みを作る。実際のスキーマ（`001_init.sql`）は Phase 1 で作成。

## Frontend詳細

Vite + React 19 (SPA) + Tailwind CSS の最小構成。
ページは「tsugite」のタイトルとステータス表示のみのプレースホルダー。

## 依存パッケージ

### Python (pyproject.toml)

- fastapi
- uvicorn[standard]
- aiosqlite
- python-frontmatter
- typer
- ruff (dev)
- pytest (dev)
- pytest-asyncio (dev)
- httpx (dev, テスト用)

### Node (package.json)

- vite
- @vitejs/plugin-react
- react / react-dom
- tailwindcss / @tailwindcss/postcss
- @biomejs/biome (dev)
- typescript / @types/react / @types/node (dev)

## Error Handling

Phase 0ではDB初期化失敗時のみエラーハンドリング。ディレクトリ作成失敗やSQLite接続失敗はそのまま例外を上げてサーバー起動を中断する。
