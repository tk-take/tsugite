"""FastAPIアプリケーション定義。

lifespan でDB初期化・hooks設定・TerminalRelayManagerの管理を行い、
各ドメインのRouterを登録する。
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from app.config import TASKBASE_DIR
from app.db.connection import init_db
from app.events.ws_handler import events_ws_handler
from app.exception_handlers import task_manager_error_handler
from app.exceptions import TaskManagerError
from app.files.router import router as files_router
from app.hooks.router import router as hooks_router
from app.projects.router import router as projects_router
from app.sessions.hooks_config import ensure_hooks_config
from app.sessions.router import router as sessions_router
from app.tasks.router import router as tasks_router
from app.terminal.relay import TerminalRelayManager
from app.terminal.ws_handler import router as terminal_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """アプリケーションのライフサイクル管理。

    起動時: DB初期化 → hooks設定書き出し → TerminalRelayManager生成
    終了時: 全Relayのクリーンアップ
    """
    await init_db()
    try:
        ensure_hooks_config(TASKBASE_DIR)
    except Exception:
        logger.warning("Failed to write hooks config", exc_info=True)

    _app.state.terminal_relay_manager = TerminalRelayManager()
    try:
        yield
    finally:
        await _app.state.terminal_relay_manager.cleanup_all()


app = FastAPI(title="tsugite", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.add_exception_handler(TaskManagerError, task_manager_error_handler)
app.include_router(tasks_router)
app.include_router(sessions_router)
app.include_router(hooks_router)
app.include_router(files_router)
app.include_router(projects_router)
app.include_router(terminal_router)


@app.websocket("/ws/events")
async def ws_events(websocket: WebSocket) -> None:
    """EventBusイベントをフロントエンドに配信するWebSocketエンドポイント。"""
    await events_ws_handler(websocket)


@app.get("/health")
async def health() -> dict[str, str]:
    """ヘルスチェック用エンドポイント。"""
    return {"status": "ok"}
