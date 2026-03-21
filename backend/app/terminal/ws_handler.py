"""ターミナルI/O中継用WebSocketエンドポイント。

xterm.js（ブラウザ）とtmuxセッション間の入出力をWebSocket経由で双方向に中継する。
接続時にDB/tmux生存確認 → スクロールバック送信 → メッセージループの順で処理する。
"""

import json
import logging

import aiosqlite
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.dependencies import get_db
from app.event_bus import SessionStatusChanged, event_bus
from app.sessions import repository as session_repository
from app.sessions import tmux_gateway
from app.terminal.relay import TerminalRelayManager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws/terminal/{session_id}")
async def terminal_websocket(
    websocket: WebSocket,
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> None:
    """xterm.jsとtmux間のターミナルI/OをWebSocketで中継する。"""
    # 1. WebSocket接続を受け入れる（FastAPIではaccept前にcloseできないため先にaccept）
    await websocket.accept()

    # 2. DBからセッション情報を取得
    session = await session_repository.get_by_id(db, session_id)
    if not session:
        await websocket.close(code=4404, reason="session not found")
        return

    tmux_name = session["tmux_name"]

    # 3. tmuxセッションの生存確認
    if not await tmux_gateway.has_session(tmux_name):
        # tmux消失 → DBステータスをfinishedに自動修復
        await session_repository.update_status(db, session_id, "finished")
        await event_bus.publish(
            SessionStatusChanged(
                session_id=session_id,
                task_id=session["task_id"] or "",
                new_status="finished",
            )
        )
        await websocket.close(code=4410, reason="tmux session lost")
        return

    # 4. relay取得（既存）または新規作成
    manager: TerminalRelayManager = websocket.app.state.terminal_relay_manager
    try:
        relay = await manager.get_or_create(tmux_name)
    except Exception:
        logger.exception("Failed to start pipe-pane for %s", tmux_name)
        await websocket.close(code=4500, reason="pipe-pane failed")
        return

    # 5. スクロールバックバッファを送信（接続直後の画面復元用）
    try:
        scrollback = await relay.capture_scrollback()
        if scrollback:
            await websocket.send_bytes(scrollback)
    except Exception:
        logger.warning("Failed to capture scrollback for %s", tmux_name)

    # 6. クライアント登録
    relay.add_client(websocket)
    logger.info("Client added for %s (total: %d)", tmux_name, len(relay._clients))

    try:
        # 7. メッセージループ: クライアントからのinput/resizeを処理
        while True:
            message = await websocket.receive_text()
            try:
                data = json.loads(message)
            except json.JSONDecodeError:
                logger.warning("Invalid JSON from client: %s", message[:100])
                continue

            msg_type = data.get("type")
            if msg_type == "input":
                try:
                    await relay.send_input(data["data"])
                except Exception:
                    logger.warning("send-keys failed for %s", tmux_name, exc_info=True)
            elif msg_type == "resize":
                try:
                    await relay.resize(data["cols"], data["rows"])
                except Exception:
                    logger.warning(
                        "resize-window failed for %s", tmux_name, exc_info=True
                    )
    except (WebSocketDisconnect, RuntimeError):
        logger.info("WebSocket disconnected for %s", tmux_name)
    finally:
        # 8. クリーンアップ: クライアント解除、最後のクライアントならrelay停止
        relay.remove_client(websocket)
        logger.info(
            "Client removed for %s (remaining: %d)", tmux_name, len(relay._clients)
        )
        if not relay._clients:
            await manager.remove(tmux_name)
