"""WebSocket endpoint for terminal I/O relay."""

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
    """Relay terminal I/O between xterm.js and tmux via WebSocket."""
    # 1. Accept the WebSocket connection first
    await websocket.accept()

    # 2. Look up the session in DB
    session = await session_repository.get_by_id(db, session_id)
    if not session:
        await websocket.close(code=4404, reason="session not found")
        return

    tmux_name = session["tmux_name"]

    # 3. Check tmux session is alive
    if not await tmux_gateway.has_session(tmux_name):
        # tmux gone — repair DB status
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

    # 4. Get or create relay
    manager: TerminalRelayManager = websocket.app.state.terminal_relay_manager
    try:
        relay = await manager.get_or_create(tmux_name)
    except Exception:
        logger.exception("Failed to start pipe-pane for %s", tmux_name)
        await websocket.close(code=4500, reason="pipe-pane failed")
        return

    # 5. Send scrollback
    try:
        scrollback = await relay.capture_scrollback()
        if scrollback:
            await websocket.send_bytes(scrollback)
    except Exception:
        logger.warning("Failed to capture scrollback for %s", tmux_name)

    # 6. Register client
    relay.add_client(websocket)
    logger.info("Client added for %s (total: %d)", tmux_name, len(relay._clients))

    try:
        # 7. Message loop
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
        # 8. Cleanup
        relay.remove_client(websocket)
        logger.info(
            "Client removed for %s (remaining: %d)", tmux_name, len(relay._clients)
        )
        if not relay._clients:
            await manager.remove(tmux_name)
